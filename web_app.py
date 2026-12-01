# -*- coding: utf-8 -*-
"""
政策助手的网页后端（只用 Python 标准库，不装 Flask）。

为什么必须有后端，不能纯网页：
    Key 放在网页的 JS 里，等于贴在公告栏上。浏览器里按 F12 就能看到，
    谁访问都能拿走你的余额。所以必须由这台机器上的程序拿着 Key 去调，
    网页只跟本机程序说话。

三个地址：
    GET  /            页面本身
    POST /api/ask     问一个问题，跑完整 RAG 四步，返回 JSON
    GET  /api/stats   知识库规模（页面顶部显示）

启动：
    .venv\\Scripts\\python.exe web_app.py
然后浏览器打开 http://127.0.0.1:8000
"""
import json
import os
import sys
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from openai import OpenAI

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
sys.path.insert(0, HERE)

import rag_answer as R
from search_chunks import load, build_idf

PORT = 8000
MAX_Q = 120        # 问题最长字数，防止有人贴几万字把额度打光

# ---- 启动时加载一次，之后每个请求复用 ----
print("正在加载知识库 ...")
RECS = load()
DF = build_idf(RECS)
N = len(RECS)
CLIENT = OpenAI(api_key=R.load_key(), base_url=R.BASE_URL)
DOCS = len({r["doc_no"] for r in RECS})
print("已加载 %d 块 / %d 份文件" % (N, DOCS))


class Handler(BaseHTTPRequestHandler):
    server_version = "PolicyRAG/1.0"

    def log_message(self, fmt, *args):
        # 默认日志太吵，只留一行
        sys.stderr.write("  %s\n" % (fmt % args))

    # ---------- 工具 ----------

    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _file(self, path):
        if not os.path.isfile(path):
            self._json({"error": "找不到 " + os.path.basename(path)}, 404)
            return
        with open(path, "rb") as f:
            data = f.read()
        ctype = "text/html; charset=utf-8" if path.endswith(".html") else "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- GET ----------

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/stats":
            self._json({"chunks": N, "docs": DOCS,
                        "doc_nos": sorted({r["doc_no"] for r in RECS})})
            return

        if path == "/":
            path = "/index.html"

        full = os.path.abspath(os.path.join(WEB, path.lstrip("/")))
        # 防目录穿越：请求 /../../.env 这类路径一律拒掉
        if not full.startswith(WEB + os.sep):
            self._json({"error": "非法路径"}, 403)
            return
        self._file(full)

    # ---------- POST ----------

    def do_POST(self):
        if urlparse(self.path).path != "/api/ask":
            self._json({"error": "没有这个接口"}, 404)
            return

        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self._json({"error": "请求格式不对"}, 400)
            return

        q = (body.get("q") or "").strip()
        if not q:
            self._json({"error": "问题是空的"}, 400)
            return
        if len(q) > MAX_Q:
            self._json({"error": "问题太长，请控制在 %d 字以内" % MAX_Q}, 400)
            return

        t0 = time.time()
        try:
            r = R.ask_rag(CLIENT, RECS, DF, N, q, verbose=False)
        except Exception as e:
            # 把真实错误原样返回给前端，不要在网页上假装成功
            name = type(e).__name__
            msg = str(e)
            if "401" in msg or "Authentication" in name:
                msg = "Key 无效或已过期，检查 .env"
            elif "402" in msg or "Insufficient" in msg:
                msg = "账户余额不足，去官网充值"
            self._json({"error": "%s：%s" % (name, msg)}, 500)
            return

        r["seconds"] = round(time.time() - t0, 1)
        self._json(r)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("\n  政策助手已启动：http://127.0.0.1:%d" % PORT)
    print("  按 Ctrl+C 停止\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
