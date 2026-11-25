# -*- coding: utf-8 -*-
"""
collect_mmb.py — 用慢慢买(manmanbuy)补全 price_compare.csv 的京东/拼多多列。

背景：识货 Web 无滑雪服数据、京东搜索被频控+反爬拦截，故改用慢慢买这个跨平台比价聚合站
（对咱们的小众淘宝品牌 John snow / COSONE / JEEP 等也有收录）。

做法：对 ski_suits.csv 每款商品，按品牌去慢慢买搜，直接解析搜索结果卡片
（卡片自带 平台 itemMall + 价格 itemSubTitle + 标题 + 去购买链接，**无需进详情页**，
从而避开详情页的滑块验证码）。用标题关键词重叠挑出最贴近的京东/拼多多报价回填。
匹配为品牌级（同品牌同品类，未必 100% 同 SKU），无同品牌爆料的平台留空。

用法：python collect_mmb.py
      python collect_mmb.py --only "John snow"   # 只补含该关键词的商品
"""
import os, re, sys, time, random
from urllib.parse import quote
import pandas as pd
from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.abspath(__file__))
SUIT_CSV = os.path.join(BASE, "ski_suits.csv")
PRICE_CSV = os.path.join(BASE, "price_compare.csv")
LOG_PATH = os.path.join(BASE, "collect_mmb.log")

KNOWN_BRAND = ["John snow", "COSONE", "INWIND", "ARCTIC QUEEN", "JEEP", "B家"]


def log(msg):
    print(msg, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def extract_brand(title):
    t = title or ""
    for b in KNOWN_BRAND:
        if b.lower() in t.lower():
            return b
    # 无已知品牌：取首个空格前片段（去掉"新款/男女"等无辨识度前缀太麻烦，直接用前 10 字）
    return t.split(" ")[0][:10] or t[:10]


def card_brand(title):
    """从慢慢买卡片标题里识别已知品牌（小写）。识别不到返回 None。"""
    t = (title or "").lower()
    for b in KNOWN_BRAND:
        if b.lower() in t:
            return b.lower()
    return None


# 仅接受含这些滑雪品类关键词的卡片，过滤掉 CPU 散热器/咖啡机/威士忌等串错结果
SKI_KW = ["滑雪", "雪服", "雪裤", "单板", "双板"]


def overlap(title_a, title_b):
    """标题相似度（Jaccard，大小写不敏感）。

    修复两处旧 bug：
    1) 之前大小写敏感→"john"!="JOHN"→交集恒空→全 0.00；
    2) 之前用单一字符类 [一-鿕a-z0-9]+ 把拉丁/中文混成一段→切分异常。
    现改为：拉丁/数字整体为 token，中文逐字拆分（[a-z0-9]+|[一-鿕]），
    既能整块奖励品牌命中，又能靠年份/中文描述区分同品牌不同型号。
    """
    def tokens(t):
        t = (t or "").lower().replace(" ", "")
        return set(re.findall(r"[a-z0-9]+|[一-鿕]", t))
    a, b = tokens(title_a), tokens(title_b)
    if not a or not b:
        return 0.0
    return len(a & b) / max(len(a), len(b))


def norm_mall(mall):
    m = (mall or "")
    if "京东" in m:
        return "京东"
    if "拼多多" in m or "拼夕夕" in m:
        return "拼多多"
    if "淘宝" in m or "天猫" in m:
        return "淘宝"
    return m.strip()


CARD_JS = """() => {
  const cards = Array.from(document.querySelectorAll('[class*="DiscountItemPC_discountItem"]'));
  return cards.map(c => {
    const titleEl = c.querySelector('[class*="itemTitle"] a') || c.querySelector('a[title]');
    const subEl = c.querySelector('[class*="itemSubTitle"]');
    const mallEl = c.querySelector('[class*="itemMall"]');
    const goEl = c.querySelector('[class*="itemGoBuy"]');
    const imgEl = c.querySelector('img');
    const href = (goEl && goEl.getAttribute('href')) || (titleEl && titleEl.getAttribute('href')) || '';
    return {
      title: (titleEl && (titleEl.getAttribute('title') || titleEl.innerText)) || '',
      price: (subEl && subEl.innerText) || '',
      mall: (mallEl && mallEl.innerText) || '',
      link: href,
      img: (imgEl && imgEl.getAttribute('src')) || ''
    };
  }).filter(x => x.title && x.price);
}"""


def find_rec(records, name):
    """在 records（list[dict]）里按商品名称找下标；找不到返回 None。"""
    for i, r in enumerate(records):
        if str(r.get("商品名称", "")).strip() == name.strip():
            return i
    return None


JD_PDD_COLS = ["京东售价", "京东链接", "拼多多售价", "拼多多链接"]


def main():
    only = None
    if "--only" in sys.argv:
        i = sys.argv.index("--only")
        if i + 1 < len(sys.argv):
            only = sys.argv[i + 1]
    force = "--force" in sys.argv

    df_suit = pd.read_csv(SUIT_CSV, encoding="utf-8-sig")
    if os.path.exists(PRICE_CSV):
        df_price = pd.read_csv(PRICE_CSV, encoding="utf-8-sig")
    else:
        df_price = pd.DataFrame(columns=["商品名称", "淘宝售价", "京东售价", "拼多多售价",
                                         "淘宝链接", "京东链接", "拼多多链接"])

    # 用 records 列表做所有修改，避免 pandas 2.x 的 .at 就地写入崩溃
    records = df_price.to_dict("records")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"])
        ctx = browser.new_context(viewport={"width": 1380, "height": 880})
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        page = ctx.new_page()

        for row in df_suit.to_dict("records"):
            name = str(row["商品名称"])
            if only and only.lower() not in name.lower():
                continue

            i = find_rec(records, name)
            if i is not None:
                r = records[i]
                jd_done = str(r.get("京东售价", "")).strip() not in ("", "nan", "None")
                pdd_done = str(r.get("拼多多售价", "")).strip() not in ("", "nan", "None")
                if (jd_done or pdd_done) and not force:
                    log(f"⊘ 已填，跳过：{name[:30]}")
                    continue
                if force:  # 清空本行目标列，强制重采
                    for col in JD_PDD_COLS:
                        records[i][col] = ""

            brand = extract_brand(name)
            kw = f"{brand} 滑雪服"
            url = ("https://s.manmanbuy.com/pc/search/result?keyword="
                   + quote(kw) + "&btnSearch=搜索")
            log(f"\n=== 搜 [{brand}]：{name[:28]} ===")
            # 重试：浏览器首搜/偶发加载失败会返回 0 卡片，重试可恢复
            cards = []
            for attempt in range(3):
                try:
                    page.goto(url, timeout=45000, wait_until="domcontentloaded")
                except Exception as e:
                    log(f"  搜索打开失败(第{attempt+1}次): {e}")
                    time.sleep(2)
                    continue
                try:
                    page.wait_for_selector('[class*="DiscountItemPC_discountItem"]', timeout=15000)
                except Exception:
                    pass
                time.sleep(random.uniform(2.5, 4.5))
                try:
                    cards = page.evaluate(CARD_JS)
                except Exception as e:
                    log(f"  解析卡片失败(第{attempt+1}次): {e}")
                    cards = []
                if cards:
                    break
                log(f"  第{attempt+1}次未取到卡片，重试…")
                time.sleep(random.uniform(2, 4))
            if not cards:
                log("  ⚠ 多次重试仍无卡片，跳过本商品")
                pd.DataFrame(records, columns=list(df_price.columns)).to_csv(
                    PRICE_CSV, index=False, encoding="utf-8-sig")
                time.sleep(random.uniform(2, 4))
                continue
            log(f"  卡片数: {len(cards)}")
            from collections import Counter
            mc = Counter((c.get("mall") or "").strip() for c in cards)
            log(f"  平台分布: {dict(mc)}")

            found = {}  # plat -> (score, price, link, title)
            skipped_brand = 0
            skipped_cat = 0
            for c in cards:
                pk = norm_mall(c["mall"])
                if pk not in ("京东", "拼多多"):
                    continue
                cb = card_brand(c["title"])
                # 品牌一致性：卡片品牌必须==本商品品牌，否则跳过（防串品牌：迪卡侬/伯希和/COLDELEMENT…）
                if cb is None or cb != brand.lower():
                    skipped_brand += 1
                    continue
                # 品类一致性：必须是滑雪服类，过滤 CPU 散热器/咖啡机/威士忌等串错结果
                if not any(k in c["title"] for k in SKI_KW):
                    skipped_cat += 1
                    continue
                m = re.search(r"([\d]+(?:\.\d+)?)", c["price"].replace(",", ""))
                if not m:
                    continue
                price = float(m.group(1))
                btitle = c["title"]
                link = c["link"]
                if link and not link.startswith("http"):
                    link = "https://cu.manmanbuy.com" + link if link.startswith("/") else "https://" + link.lstrip("/")
                sc = overlap(name, btitle)
                log(f"    [{pk}] ¥{price} | {btitle[:26]} | 重叠={sc:.2f}")
                if pk not in found or sc > found[pk][0]:
                    found[pk] = (sc, price, link, btitle)
            if skipped_brand or skipped_cat:
                log(f"  （跳过 串品牌={skipped_brand} 非滑雪类={skipped_cat}）")

            # 准备回写（先落到临时 dict，循环外统一提交，避免中途崩溃丢数据）
            pending = {}
            for plat_key in ("京东", "拼多多"):
                if plat_key in found:
                    pending[plat_key] = found[plat_key]

            if pending:
                if i is None:
                    newrow = {c: "" for c in df_price.columns}
                    newrow["商品名称"] = name
                    records.append(newrow)
                    i = len(records) - 1
                for plat_key, (sc, price, link, btitle) in pending.items():
                    col, lcol = f"{plat_key}售价", f"{plat_key}链接"
                    cur = str(records[i].get(col, "")).strip()
                    if cur in ("", "nan", "None"):
                        records[i][col] = float(price)
                        if link:
                            records[i][lcol] = link
                        log(f"  ✓ 填 {plat_key}：¥{price}  ({btitle[:22]})")
            else:
                log(f"  ⚠ 未找到京东/拼多多同品牌爆料")

            # 每个商品搜完即落盘，防崩溃丢进度
            pd.DataFrame(records, columns=list(df_price.columns)).to_csv(
                PRICE_CSV, index=False, encoding="utf-8-sig")
            time.sleep(random.uniform(2, 4))

        try:
            browser.close()
        except Exception:
            pass

    df = pd.read_csv(PRICE_CSV, encoding="utf-8-sig")
    log(f"\n=== 结束：{len(df)} 行 | 京东有价 {df['京东售价'].notna().sum()} | 拼多多有价 {df['拼多多售价'].notna().sum()} ===")


if __name__ == "__main__":
    main()
