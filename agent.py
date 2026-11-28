# -*- coding: utf-8 -*-
"""
agent.py — 滑雪服导购智能体（课程大作业）

运行：
  python agent.py              # 交互对话（LLM 版：优先 LangChain，缺依赖自动切原生客户端）
  python agent.py --rule      # 规则版对话（无需任何 Key，离线可跑）
  python agent.py --demo      # 三条固定问题自测

LLM 配置（项目根目录 .env 或环境变量，兼容 OpenAI 兼容接口：DeepSeek/智谱/通义…）：
  SKI_LLM_API_KEY   必填才启用 LLM 版
  SKI_LLM_BASE_URL  默认 https://api.deepseek.com/v1
  SKI_LLM_MODEL     默认 deepseek-chat

没配 Key 时自动降级为规则版，保证课程演示随时能跑。
"""
import json
import os
import re
import sys
import urllib.request

from ski_tools import price_compare_text, ski_filter_text


def _load_env():
    """读取项目根目录 .env（不覆盖已有环境变量）。"""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


_load_env()

# 中转站是国内可直连的地址，剥离代理环境变量（沙盒代理会把它重定向成 308）
for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
           "all_proxy", "ALL_PROXY"):
    os.environ.pop(_k, None)

SYSTEM_PROMPT = """你是「滑雪服导购助手」，帮用户挑选滑雪服并比价。

数据来源：本地 ski_suits.csv（商品主数据）和 price_compare.csv（三平台比价），你只能依据工具返回的结果回答，绝不编造商品、价格或参数。

工具使用规则：
1. 用户描述了任何偏好（滑行类型/品类/预算/温度/防水/品牌关键词）→ 调用 tool_ski_filter。
2. 用户问价格、哪里买便宜、平台对比 → 调用 tool_price_compare，keyword 用商品名称里的关键片段（如品牌名）。
3. 工具返回为空时如实告知并建议放宽条件，不要硬凑。
4. 推荐时给出：商品名称、平台、价格、关键参数（防水/耐寒/品类）、优缺点一句话。
5. 温度参数约定：用户说"能扛零下15度"→ temp_limit=-15。
6. 一次最多推荐 5 款，按价格从低到高。
"""


# ---------------------------------------------------------------- LLM 版

def build_agent():
    try:
        from langchain.agents import AgentExecutor, create_tool_calling_agent
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.tools import tool
        from langchain_openai import ChatOpenAI
    except ImportError as e:
        return None, f"缺少 LangChain 依赖（{e}）。先运行: pip install -r requirements.txt"

    api_key = os.getenv("SKI_LLM_API_KEY", "")
    if not api_key:
        return None, "未设置 SKI_LLM_API_KEY"

    @tool
    def tool_ski_filter(ride_type: str = "", category: str = "", keyword: str = "",
                        budget_min: float = None, budget_max: float = None,
                        temp_limit: float = None, waterproof_min: float = None,
                        top_n: int = 5) -> str:
        """按条件筛选本地滑雪服数据。ride_type: 单板/双板/野雪/公园; category: 硬壳/夹棉/羽绒/连体;
        keyword: 商品名关键词(品牌等); budget_min/budget_max: 预算区间(元);
        temp_limit: 需承受的最低温度℃(如-15); waterproof_min: 防水指数下限(mm)"""
        return ski_filter_text(ride_type=ride_type, category=category, keyword=keyword,
                               budget_min=budget_min, budget_max=budget_max,
                               temp_limit=temp_limit, waterproof_min=waterproof_min,
                               top_n=top_n)

    @tool
    def tool_price_compare(keyword: str) -> str:
        """同名商品跨平台比价。keyword 传商品名称中的关键片段（品牌名或型号），返回淘宝/京东/拼多多三平台价格、最便宜平台与链接。"""
        return price_compare_text(keyword)

    llm = ChatOpenAI(
        api_key=api_key,
        base_url=os.getenv("SKI_LLM_BASE_URL", "") or "https://api.deepseek.com/v1",
        model=os.getenv("SKI_LLM_MODEL", "") or "deepseek-chat",
        temperature=0,
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])
    agent = create_tool_calling_agent(llm=llm, tools=[tool_ski_filter, tool_price_compare],
                                      prompt=prompt)
    return AgentExecutor(agent=agent, tools=[tool_ski_filter, tool_price_compare],
                         verbose=True, handle_parsing_errors=True), None


# ---------------------------------------------- 原生客户端（无 langchain 依赖）

TOOLS_SCHEMA = [
    {"type": "function", "function": {
        "name": "tool_ski_filter",
        "description": ("按条件筛选本地滑雪服数据。ride_type: 单板/双板/野雪/公园; "
                        "category: 硬壳/夹棉/羽绒/连体; keyword: 商品名关键词(品牌等); "
                        "budget_min/budget_max: 预算区间(元); temp_limit: 需承受的最低温℃(如-15); "
                        "waterproof_min: 防水指数下限(mm)"),
        "parameters": {"type": "object", "properties": {
            "ride_type": {"type": "string"}, "category": {"type": "string"},
            "keyword": {"type": "string"}, "budget_min": {"type": "number"},
            "budget_max": {"type": "number"}, "temp_limit": {"type": "number"},
            "waterproof_min": {"type": "number"}, "top_n": {"type": "integer"},
        }},
    }},
    {"type": "function", "function": {
        "name": "tool_price_compare",
        "description": "同名商品跨平台比价。keyword 传商品名称中的关键片段（品牌名或型号）。",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string"},
        }, "required": ["keyword"]}},
    }]


def _exec_tool(name, args: dict) -> str:
    if name == "tool_ski_filter":
        return ski_filter_text(**args)
    if name == "tool_price_compare":
        return price_compare_text(args.get("keyword", ""))
    return f"未知工具: {name}"


def _chat_api(messages):
    """直接 POST OpenAI 兼容接口（标准库实现，无第三方依赖）。5xx 自动重试 2 次。"""
    import time as _time
    base = (os.getenv("SKI_LLM_BASE_URL", "") or "https://api.deepseek.com/v1").rstrip("/")
    url = base + "/chat/completions"
    body = {
        "model": os.getenv("SKI_LLM_MODEL", "") or "deepseek-chat",
        "messages": messages,
        "tools": TOOLS_SCHEMA,
        "temperature": 0,
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + os.getenv("SKI_LLM_API_KEY", ""),
                 # 中转站 WAF 拦截 Python-urllib 默认 UA，伪装成浏览器
                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SkiAgent/1.0"})
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt < 2:   # 网关抖动，退避重试
                last_err = e
                _time.sleep(2 * (attempt + 1))
                continue
            raise
    raise last_err


def native_answer(q: str) -> str:
    """原生工具调用循环：LLM 请求工具 → 本地执行 → 回传结果，最多 5 轮。"""
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": q}]
    for _ in range(5):
        try:
            resp = _chat_api(messages)
        except Exception as e:
            return f"[API 调用失败] {e}\n可改用规则版: python agent.py --rule"
        msg = resp["choices"][0]["message"]
        calls = msg.get("tool_calls")
        if not calls:
            return msg.get("content", "（空回复）")
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         "tool_calls": calls})
        for c in calls:
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _exec_tool(c["function"]["name"], args)
            messages.append({"role": "tool", "tool_call_id": c["id"],
                             "content": result})
    return "（达到最大工具调用轮次，请换个更具体的问法）"


# ---------------------------------------------------------------- 规则版（离线兜底）

_TEMP_PAT = re.compile(r"[-−–]?(\d+)\s*[度℃]")
_BUDGET_PAT = re.compile(r"(\d{3,5})\s*(?:元|块|以内|以下|预算)?")
_RIDE_WORDS = ["单板", "双板", "野雪", "公园"]
_CAT_WORDS = ["硬壳", "夹棉", "羽绒", "连体"]
_BRAND_HINTS = ["John snow", "COSONE", "INWIND", "ARCTIC QUEEN", "JEEP", "B家"]


def _brands_in_data():
    """从真实 ski_suits.csv 收集当前在册品牌，避免写死旧示例数据的品牌。"""
    import csv
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ski_suits.csv")
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            names = [r.get("商品名称", "") for r in csv.DictReader(f)]
    except OSError:
        return list(_BRAND_HINTS)
    return [b for b in _BRAND_HINTS if any(b.lower() in n.lower() for n in names)]


def _parse_want(text: str):
    """极简意图解析：预算 / 温度 / 滑行类型 / 品类 / 品牌 / 比价。"""
    neg = "零下" in text or re.search(r"[-−–]\s*\d", text)
    temp = None
    m = _TEMP_PAT.search(text)
    if m:
        temp = -int(m.group(1)) if neg else -int(m.group(1))  # 买雪服语境默认零下
    budget = None
    if re.search(r"(预算|以内|以下|不超过)", text):
        m = _BUDGET_PAT.search(text)
        if m:
            budget = int(m.group(1))
    ride = next((w for w in _RIDE_WORDS if w in text), "")
    cat = next((w for w in _CAT_WORDS if w in text), "")
    return ride, cat, temp, budget


def rule_answer(text: str) -> str:
    q = text.strip()
    brands = [b for b in _brands_in_data() if b.lower() in q.lower()]
    is_compare = any(k in q for k in ["比价", "哪个平台", "哪里买", "多少钱", "便宜", "最便宜"])

    if is_compare:
        kw = brands[0] if brands else re.sub(
            r"(比价|哪个平台|哪里买|多少钱|最便宜|便宜|在|买|一下|帮我|看看|的|？|\?)", "", q).strip()
        out = price_compare_text(kw) if kw else "请说出要对比的品牌或商品名，例如「JEEP 哪个平台便宜」。"
        if "没有找到" in out:
            return out + "\n（提示：可以说在册品牌名，如 JEEP / John snow / COSONE。）"
        return out + "\n（口径：品牌级参考价；京东 / 拼多多来自慢慢买爆料，非同一 SKU 实时价。）"

    ride, cat, temp, budget = _parse_want(q)
    kw = brands[0] if brands else ""
    if not any([ride, cat, temp is not None, budget, kw]):
        names = "、".join(_brands_in_data()[:4])
        return ("我没太理解你的需求。可以这样说：\n"
                "· 「预算500以内有什么」\n"
                "· 「能扛零下20度的有哪些」\n"
                "· 「有没有 John snow 的雪服」\n"
                "· 「JEEP 哪个平台便宜」\n"
                f"当前在册品牌：{names} 等。")
    return ski_filter_text(ride_type=ride, category=cat, temp_limit=temp,
                           budget_max=budget, keyword=kw)


FAIL_MARK = "[API 调用失败]"


def answer_safe(text: str):
    """统一入口：优先大模型，失败自动降级规则引擎。

    返回 (answer, mode, err)：
      mode = "llm"          正常走通模型
      mode = "rule-fallback" 模型不可用（网络/上游/鉴权/额度），已用规则回答
    err 仅在降级时给出简短原因，供前端提示。
    """
    try:
        out = native_answer(text)
    except Exception as e:                       # 网络、超时、解析等
        return rule_answer(text), "rule-fallback", "%s: %s" % (type(e).__name__, str(e)[:120])
    if not out or out.startswith(FAIL_MARK):      # native_answer 内部已兜住异常
        reason = (out or "").replace(FAIL_MARK, "").strip() or "未知错误"
        return rule_answer(text), "rule-fallback", reason[:120]
    return out, "llm", ""


def run_rule_mode():
    print("—— 规则版导购（离线，无需 API Key）。输入 q 退出。——")
    while True:
        try:
            q = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q or q.lower() in ("q", "quit", "exit"):
            break
        print(rule_answer(q))


def run_llm_mode():
    executor, err = build_agent()
    if executor is None:
        if os.getenv("SKI_LLM_API_KEY"):
            print(f"[提示] {err}，已切换到原生客户端模式（无第三方依赖）。")
        else:
            print(f"[提示] {err}，已切换到规则版。")
            return run_rule_mode()
    else:
        print("—— 滑雪服导购智能体（LangChain 版）。输入 q 退出。——")
    print("—— 输入 q 退出。——")
    while True:
        try:
            q = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q or q.lower() in ("q", "quit", "exit"):
            break
        try:
            if executor is not None:
                print(executor.invoke({"input": q})["output"])
            else:
                print(native_answer(q))
        except Exception as e:
            print(f"[调用出错] {e}\n可改用规则版: python agent.py --rule")


def run_demo():
    print("== 演示（规则引擎 · 基于当前真实 CSV）==")
    for q in ["预算500以内有什么", "能扛零下20度的有哪些",
              "有没有 John snow 的雪服", "JEEP 哪个平台便宜"]:
        print(f"\n你> {q}\n{rule_answer(q)}")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--demo":
        run_demo()
    elif arg == "--rule":
        run_rule_mode()
    else:
        run_llm_mode()
