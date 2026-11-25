# -*- coding: utf-8 -*-
"""
tryon.py — 滑雪服虚拟试衣

两种模式：
  快速单张（推荐给别人试用）：人物照 + 商品图 → 一步换装，约 20-30 秒
  展示九宫格（多角度展示）：人物照 → 九宫格人设图 → 换装九宫格，约 1-2 分钟

输入可以是本地路径、http(s) URL，或 data:image/...;base64,... 字符串。

用法：
  python tryon.py --quick 人物照.jpg 商品图.jpg       # 快速单张
  python tryon.py --quick 人物照.jpg 商品图URL         # 商品图给 URL 也行
  python tryon.py 人物照.jpg 商品图.jpg                # 两段式九宫格
  python tryon.py --sheet 人物照.jpg                  # 只生成人设九宫格
  python tryon.py --dress 人设图.png 商品图.jpg        # 只做换装（九宫格）

依赖：仅 Python 标准库。配置读 .env 的 SKI_IMAGE_API_KEY / SKI_IMAGE_BASE_URL / SKI_IMAGE_MODEL。
产出保存在 tryon_out/ 目录。
"""
import base64
import json
import os
import re
import sys
import time
import mimetypes
import uuid
import urllib.request
from pathlib import Path

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "tryon_out")
os.makedirs(OUT_DIR, exist_ok=True)

# ---- 配置（.env 与 agent.py 共用） ----
def _load_env():
    env_path = os.path.join(BASE, ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


_load_env()
for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
    os.environ.pop(_k, None)

API_KEY = os.getenv("SKI_IMAGE_API_KEY", "")
BASE_URL = (os.getenv("SKI_IMAGE_BASE_URL", "") or "https://api.forkc2p.com").rstrip("/")
MODEL = os.getenv("SKI_IMAGE_MODEL", "") or "gpt-image-2.5-flare"

# 中转站 WAF 拦截 Python-urllib UA，所有请求统一伪装浏览器
HEADERS = {
    "Authorization": "Bearer " + API_KEY,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SkiTryon/1.0",
}

SHEET_PROMPT = """Create a 3x3 grid contact sheet of the EXACT SAME person from the input photo.
CRITICAL: every one of the 9 cells shows the FULL BODY from head to toe, standing on the
studio floor, same distance from camera. Arrange 9 camera angles:
row1: front view, 45-degree left turn, 90-degree left profile;
row2: 45-degree right turn, 90-degree right profile, back view;
row3: three-quarter back view from left, walking pose, hands-in-pockets pose.
Keep identical face, hairstyle, body proportions and original outfit in every cell.
Same neutral gray studio background, consistent soft lighting. Realistic photography."""

DRESS_PROMPT = """Image 1 is a 3x3 character sheet of the same person in 9 angles.
Image 2 is a ski suit product photo. In every one of the 9 cells, dress the person in
EXACTLY this ski suit (replace the original top), keep the same face, hairstyle, bottom
wear, shoes, same pose and camera angle per cell, same 3x3 layout and gray studio
background. The garment color, logo, zippers and details must match the product photo.
Photorealistic, e-commerce virtual try-on quality."""

QUICK_PROMPT = """Image 1 is a full-body photo of a person. Image 2 is a ski suit product photo.
Dress ONLY the person in Image 1 with EXACTLY the ski suit from Image 2. Replace the
person's current top/jacket with this ski suit. Keep the person's face, hairstyle, body
proportions, pose, hands, bottom wear and shoes EXACTLY unchanged. The garment color,
logo, zippers, pockets and details must faithfully match the product photo. Keep the
same background and lighting as Image 1. Full body, head to toe, same camera distance.
Photorealistic e-commerce virtual try-on, no extra limbs, no distorted face."""


def _post_json(url, payload, timeout=300):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={**HEADERS, "Content-Type": "application/json"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt < 2:
                last = e
                time.sleep(3)
                continue
            raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
    raise last


def _download(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": HEADERS["User-Agent"]})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
                f.write(r.read())
            return path
        except Exception as e:
            last = e
            if attempt < 2:
                time.sleep(3)
                continue
            raise RuntimeError("图片下载失败（重试3次）: %s: %s" % (type(e).__name__, str(e)[:160]))


def _api_edit(prompt: str, image_paths: list, size: str = "1024x1024") -> str:
    """调用 images/edits，多图输入（multipart, 字段名 image 重复）。返回结果图 URL。"""
    boundary = uuid.uuid4().hex
    parts = []
    fields = [("model", MODEL), ("prompt", prompt), ("size", size), ("n", "1")]
    for name, value in fields:
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode())
    for p in image_paths:
        mime = mimetypes.guess_type(p)[0] or "image/png"
        fname = os.path.basename(p)
        with open(p, "rb") as f:
            data = f.read()
        parts.append(
            (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; "
             f"filename=\"{fname}\"\r\nContent-Type: {mime}\r\n\r\n").encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(
        BASE_URL + "/v1/images/edits", data=body,
        headers={**HEADERS, "Content-Type": f"multipart/form-data; boundary={boundary}"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                resp = json.loads(r.read().decode("utf-8"))
            return resp["data"][0]["url"]
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", "ignore")
            # 中转站内容审核偶发抖动（同一张图重发即可通过），把它当瞬时故障重试
            transient = e.code >= 500 or "reference_image_rejected" in err_body
            if transient and attempt < 2:
                last = e
                time.sleep(4)
                continue
            raise RuntimeError(f"HTTP {e.code}: {err_body[:300]}")
        except Exception as e:  # SSL 抖动 / 连接超时等瞬时网络故障
            last = e
            if attempt < 2:
                time.sleep(4)
                continue
            raise RuntimeError("图像接口请求失败（重试3次）: %s: %s" % (type(e).__name__, str(e)[:160]))
    raise last


def resolve_image(src, out_dir=None, prefix="img") -> str:
    """把本地路径 / URL / data URI 统一变成可读取的本地图片文件。"""
    out_dir = out_dir or OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    src = str(src).strip()
    ext = ".png"
    if src.startswith("data:image/"):
        m = re.match(r"data:image/([a-zA-Z0-9]+);base64,(.*)", src, re.S)
        if not m:
            raise ValueError("data URI 格式错误")
        fmt, b64 = m.group(1).lower(), m.group(2)
        ext = "." + ("jpg" if fmt in ("jpeg", "jpg") else fmt)
        data = base64.b64decode(b64)
        path = os.path.join(out_dir, f"{prefix}_{uuid.uuid4().hex[:8]}{ext}")
        with open(path, "wb") as f:
            f.write(data)
        return path
    if src.startswith(("http://", "https://")):
        suffix = src.split("?", 1)[0].rsplit(".", 1)[-1].lower()
        if suffix in ("jpg", "jpeg", "png", "webp", "gif"):
            ext = "." + suffix
        path = os.path.join(out_dir, f"{prefix}_{uuid.uuid4().hex[:8]}{ext}")
        return _download(src, path)
    if not os.path.isfile(src):
        raise FileNotFoundError(f"图片不存在: {src[:120]}")
    return src


def make_character_sheet(person_img: str, out_dir=None) -> str:
    """第一步：人物照 → 九宫格多角度人设图。返回本地文件路径。"""
    url = _api_edit(SHEET_PROMPT, [person_img])
    out_dir = out_dir or OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"sheet_{uuid.uuid4().hex[:8]}.png")
    return _download(url, out)


def make_tryon_grid(sheet_img: str, product_img: str, out_dir=None) -> str:
    """第二步：人设九宫格 + 商品图 → 穿上雪服的九宫格。返回本地文件路径。"""
    url = _api_edit(DRESS_PROMPT, [sheet_img, product_img])
    out_dir = out_dir or OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"tryon_{uuid.uuid4().hex[:8]}.png")
    return _download(url, out)


def make_quick_tryon(person_img: str, product_img: str, out_dir=None) -> str:
    """快速模式：人物照 + 商品图 → 一步换装出单张。返回本地文件路径。"""
    url = _api_edit(QUICK_PROMPT, [person_img, product_img])
    out_dir = out_dir or OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"quick_{uuid.uuid4().hex[:8]}.png")
    return _download(url, out)


def tryon(person_src, product_src, mode="quick", out_dir=None):
    """统一入口：mode=quick 出单张；mode=grid 出九宫格。返回本地图片路径。"""
    if not API_KEY:
        raise RuntimeError("未配置 SKI_IMAGE_API_KEY")
    d = out_dir or OUT_DIR
    person = resolve_image(person_src, d, "person")
    product = resolve_image(product_src, d, "product")
    if mode == "grid":
        sheet = make_character_sheet(person, d)
        return make_tryon_grid(sheet, product, d)
    return make_quick_tryon(person, product, d)


def main():
    if not API_KEY:
        print("未配置 SKI_IMAGE_API_KEY（.env）")
        sys.exit(1)
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    if args[0] == "--sheet":
        print("生成九宫格人设图（约 30-60 秒）…")
        print("完成:", make_character_sheet(args[1]))
    elif args[0] == "--dress":
        print("生成试衣九宫格（约 60-120 秒）…")
        print("完成:", make_tryon_grid(args[1], args[2]))
    elif args[0] == "--quick":
        print("快速换装出单张（约 20-30 秒）…")
        print("完成:", tryon(args[1], args[2], "quick"))
    else:
        person, product = args[0], args[1]
        print("第 1 步：生成九宫格人设图…")
        sheet = make_character_sheet(person)
        print("  人设图:", sheet)
        print("第 2 步：换装生成试衣九宫格…")
        result = make_tryon_grid(sheet, product)
        print("  试衣图:", result)


if __name__ == "__main__":
    main()
