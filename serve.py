# -*- coding: utf-8 -*-
"""SNOWLINE 本地桥接服务 — 网页问答 + 真人照片试穿，密钥不出本机。

运行：
    python serve.py
然后浏览器打开 http://127.0.0.1:8787/

接口：
    GET  /api/health        -> {"ok":true,"model":"...","mode":"llm|offline"}
    POST /api/ask           -> {"question":"..."} -> {"answer":"...","mode":"llm"}
    GET  /api/tryon/status  -> {"ready":bool,"has_key":bool,...}
    POST /api/config        -> {"image_api_key":"..."} -> 存本机 config.json
    POST /api/tryon         -> {"person":"data:image/...","product":"URL","mode":"quick|grid"}
                            -> {"image":"data:image/png;base64,...","mode":"quick"}
    GET  /                  -> ski_web.html

设计原则：
- 只绑定 127.0.0.1，不对外网暴露
- API Key 只从 .env / 本机 config.json 读入进程，绝不返回给前端
- 网页用 file:// 双击打开时也能跨域调用（CORS 允许 null origin）
- 试穿上传的人像存在临时目录，生成后立即删除，不落盘留存
- 仅标准库依赖
"""
import base64
import json
import os
import shutil
import sys
import tempfile
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# pythonw 无控制台时 sys.stdout / sys.stderr 是 None，任何 print 都会抛异常。
# 开机自启走 pythonw，所以这里把它们重定向到临时日志，保证静默运行也不崩。
if sys.stdout is None or sys.stderr is None:
    _log_file = None
    try:
        _log_file = open(Path(tempfile.gettempdir()) / "snowline-serve.log", "a",
                         encoding="utf-8", buffering=1)
    except OSError:
        try:
            _log_file = open(os.devnull, "w", encoding="utf-8")
        except OSError:
            _log_file = None
    if _log_file is not None:
        if sys.stdout is None:
            sys.stdout = _log_file
        if sys.stderr is None:
            sys.stderr = _log_file

SILENT = "--silent" in sys.argv

HERE = Path(__file__).resolve().parent
# 本机开发时的源项目目录（可选回退）。换电脑 / 换目录时这里不存在，就只认当前目录，
# 保证 Git 上 clone 下来的人直接能跑，不会因为写死的绝对路径报错。
_SOURCE_GUESS = Path(r"C:\Users\Administrator\WorkBuddy\2026-10-28-19-38-00\ski_agent_project")
SOURCE_PROJECT = _SOURCE_GUESS if _SOURCE_GUESS.is_dir() else HERE

# agent.py / ski_tools.py / tryon.py 可能在本目录，也可能在桌面副本的「源码」子目录
SOURCE_DIR = HERE if (HERE / "agent.py").exists() else (HERE / "源码")
if not SOURCE_DIR.is_dir():
    SOURCE_DIR = SOURCE_PROJECT
sys.path.insert(0, str(SOURCE_DIR))

CONFIG_PATH = HERE / "config.json"          # 网页设置的图像 Key 存这里，不进网页、不外传


def _load_env_from(path: Path):
    """只读入尚未设置的环境变量，不覆盖调用方显式传入的配置。"""
    if not path.is_file():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return True


# 桌面副本没有 .env 时，回退读源项目，避免把密钥复制散落到桌面
ENV_CANDIDATES = [SOURCE_DIR / ".env", HERE / ".env", SOURCE_PROJECT / ".env"]
ENV_PATH = next((p for p in ENV_CANDIDATES if p.is_file()), None)
if ENV_PATH:
    _load_env_from(ENV_PATH)

# 本机 config.json（网页填写的 Key）优先级最高
LOCAL_CONFIG = {}
if CONFIG_PATH.is_file():
    try:
        LOCAL_CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        LOCAL_CONFIG = {}
if LOCAL_CONFIG.get("image_api_key"):
    os.environ["SKI_IMAGE_API_KEY"] = LOCAL_CONFIG["image_api_key"]
# 网页里填过的大模型配置同样优先于 .env（老师评审时只需在网页粘一次 Key）
for _k, _v in (("llm_api_key", "SKI_LLM_API_KEY"),
               ("llm_base_url", "SKI_LLM_BASE_URL"),
               ("llm_model", "SKI_LLM_MODEL")):
    if LOCAL_CONFIG.get(_k):
        os.environ[_v] = str(LOCAL_CONFIG[_k]).strip()

import agent  # noqa: E402  （必须在 .env 载入之后）
try:
    import tryon  # noqa: E402  图像试穿模块，缺失时试穿接口优雅降级
except Exception:
    tryon = None

MODEL = os.getenv("SKI_LLM_MODEL", "") or "deepseek-chat"
BASE_URL = os.getenv("SKI_LLM_BASE_URL", "") or "https://api.deepseek.com/v1"
HAS_KEY = bool(os.getenv("SKI_LLM_API_KEY", ""))


def _llm_model():
    return os.getenv("SKI_LLM_MODEL", "") or "deepseek-chat"


def _llm_base():
    return os.getenv("SKI_LLM_BASE_URL", "") or "https://api.deepseek.com/v1"


def _has_llm_key():
    """运行时判断：网页刚填的 Key 不等重启就要生效。"""
    return bool(os.getenv("SKI_LLM_API_KEY", "").strip())
PORT = 8787
HTML_PATH = HERE / "ski_web.html"
if not HTML_PATH.exists():
    HTML_PATH = SOURCE_PROJECT / "ski_web.html"


def _apply_image_config():
    """把当前 Key / 端点 / 模型同步给 tryon 模块（支持运行时改 Key）。"""
    if tryon is None:
        return
    tryon.API_KEY = os.getenv("SKI_IMAGE_API_KEY", "")
    tryon.BASE_URL = (os.getenv("SKI_IMAGE_BASE_URL", "") or "https://api.forkc2p.com").rstrip("/")
    tryon.MODEL = os.getenv("SKI_IMAGE_MODEL", "") or "gpt-image-2.5-flare"
    tryon.HEADERS["Authorization"] = "Bearer " + tryon.API_KEY


_apply_image_config()


def _cors(handler):
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.send_header("Cache-Control", "no-store")


def _json(handler, obj, status=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    _cors(handler)
    handler.end_headers()
    handler.wfile.write(body)


def _read_json(handler, max_bytes):
    try:
        length = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        length = 0
    if length <= 0 or length > max_bytes:
        return None, "请求为空或超过大小上限（%d MB）" % (max_bytes // 1024 // 1024)
    try:
        return json.loads(handler.rfile.read(length).decode("utf-8")), None
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "请求格式错误"


class Handler(BaseHTTPRequestHandler):
    server_version = "SnowlineBridge/2.0"

    def log_message(self, fmt, *args):
        if "/api/" in (self.path or ""):
            sys.stderr.write("  [%s] %s\n" % (self.command, self.path))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        _cors(self)
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            _json(self, {"ok": True, "model": _llm_model(),
                         "mode": "llm" if _has_llm_key() else "offline",
                         "has_llm_key": _has_llm_key(),
                         "base_url": _llm_base(),
                         "env_from": str(ENV_PATH) if ENV_PATH else None,
                         "from_config": bool(LOCAL_CONFIG.get("llm_api_key"))})
            return
        if path == "/api/tryon/status":
            has = bool(os.getenv("SKI_IMAGE_API_KEY", "")) and tryon is not None
            _json(self, {"ready": has, "has_key": bool(os.getenv("SKI_IMAGE_API_KEY", "")),
                         "module": tryon is not None,
                         "model": os.getenv("SKI_IMAGE_MODEL", "") or "gpt-image-2.5-flare",
                         "base_url": os.getenv("SKI_IMAGE_BASE_URL", "") or "https://api.forkc2p.com",
                         "config_path": str(CONFIG_PATH),
                         "from_config": bool(LOCAL_CONFIG.get("image_api_key"))})
            return
        if path in ("/", "/index.html", "/ski_web.html"):
            if not HTML_PATH.exists():
                _json(self, {"error": "ski_web.html 不存在"}, 404)
                return
            body = HTML_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            _cors(self)
            self.end_headers()
            self.wfile.write(body)
            return
        _json(self, {"error": "not found"}, 404)

    def do_POST(self):
        global LOCAL_CONFIG
        path = self.path.split("?", 1)[0]

        if path == "/api/config":
            payload, err = _read_json(self, 20000)
            if err:
                _json(self, {"error": err}, 400)
                return
            saved = []
            # 大模型：Key / 接口地址 / 模型名（任填其一即可，接口与模型可留空用默认）
            llm_key = str(payload.get("llm_api_key", "") or "").strip()
            if llm_key:
                os.environ["SKI_LLM_API_KEY"] = llm_key
                LOCAL_CONFIG["llm_api_key"] = llm_key
                saved.append("llm_api_key")
            for field, env_name in (("llm_base_url", "SKI_LLM_BASE_URL"),
                                    ("llm_model", "SKI_LLM_MODEL")):
                val = str(payload.get(field, "") or "").strip()
                if val:
                    os.environ[env_name] = val
                    LOCAL_CONFIG[field] = val
                    saved.append(field)
            # 图像模型：试穿用
            img_key = str(payload.get("image_api_key", "") or "").strip()
            if img_key:
                os.environ["SKI_IMAGE_API_KEY"] = img_key
                LOCAL_CONFIG["image_api_key"] = img_key
                _apply_image_config()
                saved.append("image_api_key")
            if not saved:
                _json(self, {"error": "没有可保存的内容（Key 为空）"}, 400)
                return
            try:
                CONFIG_PATH.write_text(json.dumps(LOCAL_CONFIG, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
            except OSError as e:
                _json(self, {"error": "保存失败: %s" % e}, 500)
                return
            _json(self, {"ok": True, "saved": saved, "saved_to": str(CONFIG_PATH),
                         "llm_ready": _has_llm_key(),
                         "image_ready": bool(os.getenv("SKI_IMAGE_API_KEY", "")),
                         "model": _llm_model(),
                         "note": "Key 仅保存在本机 config.json，不会写入网页或发送给别人"})
            return

        if path == "/api/ask":
            payload, err = _read_json(self, 4000)
            if err:
                _json(self, {"error": err}, 400)
                return
            question = str(payload.get("question", "")).strip()
            if not question:
                _json(self, {"error": "问题为空"}, 400)
                return
            if not _has_llm_key():
                _json(self, {"error": "未检测到大模型 Key。点问答区右上角的「模型设置」填一个 OpenAI 兼容的 Key，或写进 .env 的 SKI_LLM_API_KEY"}, 503)
                return
            # 模型不可用（网络抖动 / 上游鉴权 / 额度耗尽）不直接报错，
            # 而是自动降级到规则引擎，保证评审现场永远能答得出来。
            try:
                answer, mode, err = agent.answer_safe(question)
            except Exception as e:
                answer, mode, err = (agent.rule_answer(question), "rule-fallback",
                                     "%s: %s" % (type(e).__name__, str(e)[:120]))
            _json(self, {"answer": answer, "mode": mode,
                         "degraded": mode != "llm", "error": err,
                         "model": _llm_model()})
            return

        if path == "/api/tryon":
            payload, err = _read_json(self, 25 * 1024 * 1024)
            if err:
                _json(self, {"error": err}, 400)
                return
            if tryon is None:
                _json(self, {"error": "未找到 tryon.py 模块"}, 503)
                return
            if not os.getenv("SKI_IMAGE_API_KEY", ""):
                _json(self, {"error": "未配置图像 Key，请在网页试穿板块点「设置 Key」填入"}, 503)
                return
            person = str(payload.get("person", "")).strip()
            product = str(payload.get("product", "")).strip()
            mode = str(payload.get("mode", "quick")).strip()
            if mode not in ("quick", "grid"):
                mode = "quick"
            if not person.startswith("data:image/") or not product:
                _json(self, {"error": "缺少人像照片或商品图"}, 400)
                return

            tmp = Path(tempfile.mkdtemp(prefix="snowline_tryon_"))
            started = time.time()
            result_path = None
            try:
                p_path = tryon.resolve_image(person, str(tmp), "person")
                pr_path = tryon.resolve_image(product, str(tmp), "product")
                result_path = tryon.tryon(p_path, pr_path, mode, out_dir=str(tmp))
                raw = Path(result_path).read_bytes()
                suffix = ".png" if raw[:1] == b"\x89" else ".jpg"
                data_uri = "data:image/png;base64," + base64.b64encode(raw).decode("ascii") \
                    if suffix == ".png" else "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
                _json(self, {"ok": True, "image": data_uri, "mode": mode,
                             "seconds": round(time.time() - started, 1),
                             "model": tryon.MODEL})
                sys.stderr.write("  [tryon] %s 完成 %.1fs\n" % (mode, time.time() - started))
            except Exception as e:
                msg = str(e)[:220]
                sys.stderr.write("  [tryon] 失败: %s\n" % msg)
                _json(self, {"error": "%s: %s" % (type(e).__name__, msg)}, 502)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            return

        _json(self, {"error": "not found"}, 404)


def _port_busy():
    """端口已被占用 = 服务已经在跑（开机自启 / 上一次没关）。"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.6)
    try:
        return s.connect_ex(("127.0.0.1", PORT)) == 0
    finally:
        s.close()


# Windows 下 SO_REUSEADDR 允许两个进程绑同一端口（请求会随机分发），
# 必须关掉，保证「第二个实例必定失败」而不是悄悄抢走一半请求。
ThreadingHTTPServer.allow_reuse_address = False


def main():
    url = "http://127.0.0.1:%d/" % PORT
    if _port_busy() and "--force" not in sys.argv:
        if not SILENT:      # 开机自启时不弹浏览器、不打印
            print("服务已在运行：%s" % url)
            print("（如需重启：python serve.py --force，或先运行 停止服务.bat）")
            try:
                import webbrowser
                webbrowser.open(url)
            except Exception:
                pass
        return

    has_img = bool(os.getenv("SKI_IMAGE_API_KEY", ""))
    if not SILENT:
        print("=" * 58)
        print(" SNOWLINE 本地导购服务 v2")
        print(" 网页   %s" % url)
        print(" 问答   /api/ask     模型 %s" % MODEL)
        print(" 试穿   /api/tryon   %s" % ("可用" if (has_img and tryon) else "待配置 Key"))
        print(" 图像   %s" % (os.getenv("SKI_IMAGE_MODEL", "") or "gpt-image-2.5-flare"))
        print(" 配置   %s" % (ENV_PATH if ENV_PATH else "未找到 .env"))
        print(" 本机Key %s" % (CONFIG_PATH if LOCAL_CONFIG.get("image_api_key") else "未设置（网页可填）"))
        print(" 密钥   仅本机进程读取，不返回给网页；人像用完即删")
        print(" 停止   Ctrl+C")
        print("=" * 58)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
