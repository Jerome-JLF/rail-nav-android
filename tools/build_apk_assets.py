# -*- coding: utf-8 -*-
"""准备 APK 用的 assets/index.html：取 H5 页面，在 </body> 前注入 tools/native_bridge.js。

H5 来源优先级：环境变量 H5_SOURCE（本地文件路径或 http(s) 地址）> 默认地址 DEFAULT_H5_SOURCE。
"""
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIDGE = os.path.join(ROOT, "tools", "native_bridge.js")
OUT = os.path.join(ROOT, "assets", "index.html")

# 默认：豆包妙搭线上页「铁路导航」的干净版 index.html（已注入过本桥的副本也兼容，检测到 __nativeLoc 就不重复注入）
DEFAULT_H5_SOURCE = "https://aka.doubaocdn.com/s/Lm03U6fHSY"


def load_html(src):
    if src.startswith("http://") or src.startswith("https://"):
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 railnav-build"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read().decode("utf-8")
    with open(src, encoding="utf-8") as f:
        return f.read()


def main():
    src = os.environ.get("H5_SOURCE") or (sys.argv[1] if len(sys.argv) > 1 else DEFAULT_H5_SOURCE)
    html = load_html(src)
    assert "window.__rail" in html, "H5 页面里没有 window.__rail，不是铁路导航页面：%s" % src
    if "__nativeLoc" not in html:
        js = open(BRIDGE, encoding="utf-8").read()
        assert "</script" not in js.lower()
        i = html.rfind("</body>")
        assert i > 0
        html = html[:i] + "<script>\n" + js + "\n</script>\n" + html[i:]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(html)
    print("assets/index.html <-", src, len(html), "chars")


if __name__ == "__main__":
    main()
