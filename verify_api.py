# -*- coding: utf-8 -*-
"""
最小 API 验证脚本。

它只做 4 件事，每件事正好对应大模型 API 的一个概念：
    [1] 读 Key          -> 你是谁（身份）
    [2] 列模型          -> 那边有什么（供货清单）
    [3] 发一句话        -> 地址 + messages（说什么、发去哪）
    [4] 看 token 用量   -> 收费怎么算（按量计费）

用法（在项目目录里）：
    .venv\\Scripts\\python.exe verify_api.py

注意：每跑一次会花掉几分钱以内的钱，因为真的调了厂商服务器。
"""
import os
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

try:
    from openai import OpenAI
except ImportError:
    print("这个 Python 里没有 openai，请用 .venv 里的 python 运行本脚本。")
    sys.exit(1)

BASE_URL = "https://api.deepseek.com"
HERE = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(HERE, ".env")


def load_key():
    """从 .env 读出密钥。只读，不打印完整内容。"""
    if not os.path.exists(ENV_PATH):
        raise SystemExit("找不到 .env，先运行 set_key.py 写入 Key。")
    with open(ENV_PATH, "r", encoding="utf-8-sig") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() == "DEEPSEEK_API_KEY":
                v = v.strip().strip('"').strip("'")
                if not v or "你的密钥" in v:
                    raise SystemExit("Key 还是占位符，运行 set_key.py 重新写入。")
                return v
    raise SystemExit(".env 里没找到 DEEPSEEK_API_KEY 这一行。")


print("=" * 60)
print("  最小 API 验证")
print("=" * 60)

# ---------- [1] 身份 ----------
key = load_key()
print("\n[1] 读 Key —— 证明你是谁")
print("    长度 %d 位，开头 %s***（完整内容不打印，更不能进代码）" % (len(key), key[:3]))

client = OpenAI(api_key=key, base_url=BASE_URL)

# ---------- [2] 供货清单 ----------
print("\n[2] 问服务器：你现在有哪些模型可用？")
try:
    ids = [m.id for m in client.models.list().data]
    print("    可用模型：" + (", ".join(ids) if ids else "（空）"))
except Exception as e:
    print("    这一步失败：" + type(e).__name__ + " / " + str(e)[:160])
    print("    可能原因：网络不通、Key 无效、或该平台不提供 /models 接口。")
    ids = []

if ids:
    MODEL = "deepseek-flash" if "deepseek-flash" in ids else ids[0]
else:
    MODEL = "deepseek-flash"
if ids and "deepseek-flash" not in ids:
    print("    注意：代码里写死的 deepseek-flash 已不在清单里，本次改用 " + MODEL)

# ---------- [3] 发一句话 ----------
print("\n[3] 发一句话 —— 地址 + messages")
print("    地址 : " + BASE_URL)
print("    模型 : " + MODEL)
messages = [
    {"role": "system", "content": "你是助教，一句话回答，不超过 25 个字。"},
    {"role": "user", "content": "用一句话说明大模型 API 是什么。"},
]
print("    messages 里有 %d 条：%s" % (len(messages), " -> ".join(m["role"] for m in messages)))

t0 = time.time()
try:
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0,
        max_tokens=400,
        # 关键一行：关掉思考。不关的话，推理过程会吃满 max_tokens，正文变空。
        # 第一次跑这个脚本没加它，就踩到了：completion_tokens=120=max_tokens，content 是空字符串。
        extra_body={"thinking": {"type": "disabled"}},
    )
except Exception as e:
    err = str(e)
    print("\n    调用失败：" + type(e).__name__)
    print("    原文：" + err[:300])
    print("\n    按错误码自查：")
    print("      401 = Key 不对（检查 sk- 开头、有没有多余空格）")
    print("      402 = 余额不足（platform.deepseek.com 充值，最低 10 元）")
    print("      404 = 模型名不对（见上面 [2] 的可用清单）")
    print("      429 = 请求太频繁")
    print("      连接错误 = 网络问题")
    sys.exit(1)

cost_s = time.time() - t0

# ---------- [4] 结果与计费 ----------
answer = (resp.choices[0].message.content or "").strip()
reasoning = getattr(resp.choices[0].message, "reasoning_content", None)
u = resp.usage

details = getattr(u, "completion_tokens_details", None)
r_tokens = getattr(details, "reasoning_tokens", 0) if details else 0

print("\n[4] 它回来了")
print("    AI 说：" + (answer if answer else "（空）"))
print("    耗时  ：%.1f 秒" % cost_s)
if reasoning:
    preview = reasoning.strip().replace("\n", " ")[:90]
    print("    [内部思考] " + preview + "...")

print("\n    token 用量（这就是账单）：")
print("      输入 prompt_tokens      = %d   （你发过去的部分）" % u.prompt_tokens)
print("      输出 completion_tokens  = %d   （模型回给你的部分）" % u.completion_tokens)
if r_tokens:
    print("        其中推理 reasoning   = %d   （看不见，但也要钱）" % r_tokens)
print("      合计 total_tokens       = %d" % u.total_tokens)

if not answer:
    print("\n    [!] 正文为空，两个可能：")
    print("        1) 推理把 max_tokens 吃光 -> 关掉 thinking 或调大 max_tokens")
    print("        2) 模型确实没话说 -> 换个问法")
    sys.exit(2)

print("\n    注意：输入和输出是分开计价的，输出通常更贵。")
print("    具体单价看官网价格页，各家会调价，别背数字。")

print("\n" + "=" * 60)
print("  验证通过：Key 有效、网络通畅、模型可调用、有正文返回。")
print("=" * 60)
