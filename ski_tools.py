# -*- coding: utf-8 -*-
"""
ski_tools.py — 滑雪服导购工具层（纯 pandas，无 LLM 依赖，可独立测试）

供导购主系统（agent.py）封装为 LangChain tool：
  - ski_filter()   → tool_ski_filter    按条件筛选本地滑雪服数据
  - price_compare()→ tool_price_compare 同名商品跨平台比价

数据文件（与本文件同目录，文件名固定，勿改）：
  - ski_suits.csv     商品主数据（与采集脚本输出字段一致，另加「商品链接」列）
  - price_compare.csv 三平台比价数据
"""
import os
import re

import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SUIT_CSV = os.path.join(BASE, "ski_suits.csv")
PRICE_CSV = os.path.join(BASE, "price_compare.csv")

_NUM_COLS = ["售价", "防水指数", "透湿指数", "适用最低温度"]


def _load_suits() -> pd.DataFrame:
    df = pd.read_csv(SUIT_CSV, encoding="utf-8-sig")
    for c in _NUM_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _fmt_row(r: pd.Series) -> str:
    """一行商品 -> 人类可读文本。空值字段直接跳过。"""
    parts = [f"【{r['商品名称']}】"]
    parts.append(f"{r['平台']} ¥{r['售价']:.0f}" if pd.notna(r["售价"]) else "价格未知")
    for label, col in [("防水", "防水指数"), ("透湿", "透湿指数"),
                       ("耐寒", "适用最低温度")]:
        if col in r and pd.notna(r[col]):
            v = r[col]
            v = f"{v:.0f}℃" if col == "适用最低温度" else f"{v:.0f}mm"
            parts.append(f"{label}{v}")
    for col in ["适配滑行类型", "品类", "版型"]:
        if pd.notna(r.get(col)):
            parts.append(str(r[col]))
    if pd.notna(r.get("优缺点")):
        parts.append(str(r["优缺点"]))
    if pd.notna(r.get("商品链接")):
        parts.append(str(r["商品链接"]))
    return " | ".join(parts)


def ski_filter(ride_type: str = "", category: str = "", keyword: str = "",
               budget_min=None, budget_max=None,
               temp_limit=None, waterproof_min=None, top_n: int = 5):
    """按条件筛选滑雪服。返回 list[dict]。

    temp_limit：用户需要承受的最低温度（如 -15），返回的商品「适用最低温度」≤ 该值。
    waterproof_min：防水指数下限（mm）。空值字段视为不满足数值条件。
    """
    df = _load_suits()
    if ride_type:
        df = df[df["适配滑行类型"].astype(str).str.contains(ride_type.strip(), na=False)]
    if category:
        df = df[df["品类"].astype(str).str.contains(category.strip(), na=False)]
    if keyword:
        # 品牌大小写不敏感：数据里同时存在 "John snow" 和 "john snow"
        df = df[df["商品名称"].astype(str).str.contains(keyword.strip(), case=False, na=False)]
    if budget_min is not None:
        df = df[df["售价"].notna() & (df["售价"] >= budget_min)]
    if budget_max is not None:
        df = df[df["售价"].notna() & (df["售价"] <= budget_max)]
    if temp_limit is not None:
        df = df[df["适用最低温度"].notna() & (df["适用最低温度"] <= temp_limit)]
    if waterproof_min is not None:
        df = df[df["防水指数"].notna() & (df["防水指数"] >= waterproof_min)]

    df = df.sort_values("售价", na_position="last").head(int(top_n))
    return df.to_dict("records")


def ski_filter_text(**kw) -> str:
    rows = ski_filter(**kw)
    if not rows:
        return "没有找到符合条件的滑雪服，建议放宽预算或参数要求。"
    lines = [f"找到 {len(rows)} 款："]
    lines += [f"{i}. {_fmt_row(r)}" for i, r in enumerate(rows, 1)]
    return "\n".join(lines)


def price_compare(keyword: str):
    """按商品名称关键词比价。返回 list[dict]。"""
    df = pd.read_csv(PRICE_CSV, encoding="utf-8-sig")
    kw = keyword.strip()
    hit = df[df["商品名称"].astype(str).str.contains(kw, na=False)]
    if hit.empty:
        # 退化：取名称前几个字符再试
        head = re.sub(r"\s+", "", kw)[:6]
        if head:
            hit = df[df["商品名称"].astype(str).str.replace(" ", "", regex=False)
                     .str.contains(head, na=False)]
    out = []
    for _, r in hit.iterrows():
        prices = {}
        for p in ["淘宝", "京东", "拼多多"]:
            v = pd.to_numeric(r.get(f"{p}售价"), errors="coerce")
            if pd.notna(v):
                prices[p] = float(v)
        rec = {"商品名称": r["商品名称"], "各平台价格": prices}
        if prices:
            lo_p, lo_v = min(prices.items(), key=lambda x: x[1])
            hi_v = max(prices.values())
            rec["最便宜平台"] = f"{lo_p} ¥{lo_v:.0f}"
            rec["最大差价"] = f"¥{hi_v - lo_v:.0f}" if len(prices) > 1 else "仅一平台有货"
        for p in ["淘宝", "京东", "拼多多"]:
            link = r.get(f"{p}链接")
            if pd.notna(link):
                rec[f"{p}链接"] = link
        out.append(rec)
    return out


def price_compare_text(keyword: str) -> str:
    rows = price_compare(keyword)
    if not rows:
        return f"比价表里没有找到与「{keyword}」同名的商品，请确认名称一致。"
    lines = [f"「{keyword}」比价结果 {len(rows)} 条："]
    for i, r in enumerate(rows, 1):
        ps = " / ".join(f"{p} ¥{v:.0f}" for p, v in r["各平台价格"].items()) or "无有效价格"
        lines.append(f"{i}. {r['商品名称']}\n   {ps}\n   → 最便宜：{r.get('最便宜平台','')}（{r.get('最大差价','')}）")
    return "\n".join(lines)


if __name__ == "__main__":
    # 自检：python ski_tools.py
    # 用例全部基于 ski_suits.csv 的真实分布（14 款：单板 6 / 双板 2 / 野雪 2 / 未标注 4）
    print("=== 自检1：700 元以内的单板雪服 ===")
    print(ski_filter_text(ride_type="单板", budget_max=700))

    print("\n=== 自检2：连体款 + 野雪 ===")
    print(ski_filter_text(ride_type="野雪", category="连体"))

    print("\n=== 自检3：防水指数 ≥ 15000mm ===")
    print(ski_filter_text(waterproof_min=15000))

    print("\n=== 自检4：JEEP 三平台比价 ===")
    print(price_compare_text("JEEP"))

    print("\n=== 自检5：查不存在的品牌（应明确说没有，不编造）===")
    print(price_compare_text("Burton"))
