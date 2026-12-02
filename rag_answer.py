# -*- coding: utf-8 -*-
"""
完整的 RAG：召回 -> 精排 -> 生成带出处的答案 -> 倒查出处真假。

四步各管一件事：
    1 召回  字面 IDF，从 132 块里粗挑 6 个候选（免费、快）
    2 精排  模型读这 6 段，挑出真正有答案的（花几分钱）
    3 生成  把挑中的块塞进 messages，要求"只依据材料答、必须写出处"
    4 校验  模型写的出处，逐条回查是否真在材料里（防编造）

第 4 步是这套东西和"随便问问"的分界线。上一课你被编过文号，
所以这里不信它自报的出处，一律回查。

用法：
    .venv\\Scripts\\python.exe rag_answer.py            # 跑预设问题
    .venv\\Scripts\\python.exe rag_answer.py 你的问题    # 问一个
"""
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from openai import OpenAI

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from search_chunks import load, build_idf, search

MODEL = "deepseek-flash"
BASE_URL = "https://api.deepseek.com"
RECALL = 6      # 召回几个候选
PICK = 2        # 精排后留几块给模型当材料

TRIALS = [
    "河南省人工智能产业规模的目标是多少",
    "郑州数据交易中心交易额要达到多少",
    "省里怎么帮企业省钱用AI",
    "河南省高考录取分数线是多少",
]


def load_key():
    for raw in open(os.path.join(HERE, ".env"), "r", encoding="utf-8-sig"):
        s = raw.strip()
        if s.startswith("DEEPSEEK_API_KEY"):
            return s.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(".env 里没有 Key")


def ask(client, messages, max_tokens, tag, verbose=True):
    """调一次模型，顺手把 token 账单打出来。

    verbose=False 时不出声 —— 网页版要用同一个函数，但它的输出
    不能往服务器日志里刷屏。
    """
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0,
        max_tokens=max_tokens,
        extra_body={"thinking": {"type": "disabled"}},
    )
    u = resp.usage
    if verbose:
        print("    [%s] 输入 %d + 输出 %d = %d token"
              % (tag, u.prompt_tokens, u.completion_tokens, u.total_tokens))
    return (resp.choices[0].message.content or "").strip(), u.total_tokens


# ---------- 第 2 步：精排 ----------

def rerank(client, query, cands, verbose=True):
    """让模型从候选里挑出真正含答案的块。返回 (编号列表, 理由, token)"""
    parts = []
    for i, (score, r) in enumerate(cands, 1):
        # 不能截断。切块上限就是 500 字，这里给全文。
        # 之前写 [:300]，把块尾的答案截掉了，模型只能判「没有」——
        # 表现像模型不行，实际是输入不全。评测抓出来的就是这个 bug。
        txt = r["text"].replace("\n", " ")
        parts.append("%d. 【%s 第%d页】%s" % (i, r["doc_no"], r["page"], txt))

    prompt = (
        "问题：%s\n\n"
        "候选政策片段：\n%s\n\n"
        "哪些片段里有能回答这个问题的内容？判断标准：片段里必须有答案本身，"
        "只是出现相同的关键词不算。最多挑 %d 个，没有就返回空列表。\n"
        "只输出一行 JSON，不要解释：{\"编号\": [数字...], \"理由\": \"不超过20字\"}"
    ) % (query, "\n\n".join(parts), PICK)

    text, used = ask(client, [
        {"role": "system", "content": "你是严格的政策检索评估员。只输出 JSON。"},
        {"role": "user", "content": prompt},
    ], 150, "精排", verbose)

    text = text.replace("```json", "").replace("```", "").strip()
    try:
        obj = json.loads(text)
        raw = obj.get("编号", [])
        idxs = [int(x) for x in (raw if isinstance(raw, list) else [raw])]
        idxs = [i for i in idxs if 1 <= i <= len(cands)][:PICK]
        return idxs, str(obj.get("理由", "")), used
    except Exception:
        return [], "解析失败：" + text[:40], used


# ---------- 第 3 步：生成（这里是 RAG 的核心那一下）----------

def doc_title(r):
    """从文件名里取出文件全名：去掉 .pdf、去掉开头的文号。"""
    s = r["source"].rsplit(".", 1)[0]
    if "_" in s:
        s = s.split("_", 1)[1]
    return s


def generate(client, query, picked, verbose=True):
    """把材料拼进 messages，让模型照着材料答。"""
    blocks = []
    for n, (score, r) in enumerate(picked, 1):
        # 文号和文件名都给，否则模型只能拿文号冒充文件名
        blocks.append("【材料%d】《%s》（%s）第%d页\n%s"
                      % (n, doc_title(r), r["doc_no"], r["page"],
                         r["text"].replace("\n", " ")))
    material = "\n\n".join(blocks)

    # system 定规矩：这就是「prompt 管态度」那句在工程里的落地
    system = (
        "你是河南省数字经济政策助手。只能依据下面提供的材料回答。\n"
        "规则：\n"
        "1. 材料里没有的内容，直接回答「材料中没有提及」，不许用你自己的知识补充。\n"
        "2. 必须标出处，格式写成：根据《文件名》（文号）第X页。\n"
        "3. 只引用上面给过的材料，不许引用材料之外的文件。\n"
        "4. 答案控制在 120 字以内，说清数字和结论即可。"
    )
    user = "材料：\n%s\n\n问题：%s" % (material, query)

    answer, used = ask(client, [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ], 600, "生成", verbose)
    return answer, used


# ---------- 第 4 步：倒查出处的真伪 ----------

DOC_RE = re.compile(r"[豫][^（(]{0,10}〔\d{4}〕\d+号")
PAGE_RE = re.compile(r"第\s*(\d+)\s*页")


def check_citation(answer, picked):
    """把答案里出现的文号和页码，和真正发给模型的那几块比对。

    这是防幻觉的最后一道闸：模型有可能写出一个"看着很像"的文号，
    或者引用一份它压根没收到过的文件，或者页码对不上。
    """
    cited = set(DOC_RE.findall(answer))
    real = {r["doc_no"] for _, r in picked}

    # 页码：答案里写的页，必须是材料里真给过的页
    pages_cited = {int(x) for x in PAGE_RE.findall(answer)}
    pages_real = {r["page"] for _, r in picked}
    bad_pages = pages_cited - pages_real

    if not cited:
        return "没写出处", set(), real
    fake = {c for c in cited if c not in real}
    if fake:
        return "出处造假", fake, real
    if bad_pages:
        return "页码对不上（材料给的是第%s页）" % "、".join(str(p) for p in sorted(pages_real)), cited, real
    return "出处可查", cited, real


# ---------- 编排：把四步串起来，返回结构化结果 ----------

def ask_rag(client, recs, df, N, query, verbose=True):
    """完整四步。命令行和网页共用这一份编排，不各写一遍。

    返回 dict：
        ok        有没有答案（False = 拒答）
        reason    拒答原因 / 精排理由
        sources   真正发给模型的材料（含原文，网页要拿去展开）
        answer    答案正文
        citation  出处核查结论
        tokens    这一问总共花了多少 token
    """
    out = {"query": query, "ok": False, "reason": "", "sources": [],
           "answer": "", "citation": None, "tokens": 0,
           "top_score": 0.0, "rerank_reason": ""}

    top, _ = search(query, recs, df, N, top=RECALL)
    if not top:
        out["reason"] = "召回阶段一个都没命中"
        return out
    out["top_score"] = top[0][0]

    idxs, why, t1 = rerank(client, query, top, verbose)
    out["tokens"] += t1
    out["rerank_reason"] = why
    if not idxs:
        out["reason"] = why or "候选里没有能回答的内容"
        return out

    picked = [top[i - 1] for i in idxs]
    out["sources"] = [{"doc_no": r["doc_no"], "title": doc_title(r),
                       "page": r["page"], "text": r["text"],
                       "score": round(sc * 100, 1)} for sc, r in picked]

    answer, t2 = generate(client, query, picked, verbose)
    out["tokens"] += t2
    out["answer"] = answer
    out["ok"] = True

    verdict, cited, real = check_citation(answer, picked)
    out["citation"] = {"verdict": verdict, "cited": sorted(cited), "real": sorted(real)}
    return out


def main():
    recs = load()
    df = build_idf(recs)
    N = len(recs)
    client = OpenAI(api_key=load_key(), base_url=BASE_URL)

    queries = [" ".join(sys.argv[1:])] if len(sys.argv) > 1 else TRIALS
    total_token = 0
    print("知识库 %d 块｜每题：召回 %d -> 精排留 %d -> 生成\n" % (N, RECALL, PICK))

    for q in queries:
        print("=" * 76)
        print("问：" + q)
        print("=" * 76)

        # verbose=False：让 ask_rag 只管算，打印由这里统一负责，
        # 否则精排的日志会跑到「召回」那行前面，顺序就乱了
        r = ask_rag(client, recs, df, N, q, verbose=False)
        total_token += r["tokens"]
        print("  召回 %d 个候选，字面分最高 %.0f%%" % (RECALL, r["top_score"] * 100))

        if not r["ok"]:
            print("  拒答：%s" % r["reason"])
            print()
            continue

        print("  精排选中 %d 块：%s"
              % (len(r["sources"]),
                 "、".join("%s 第%d页" % (s["doc_no"], s["page"]) for s in r["sources"])))
        print("    理由：%s" % r["rerank_reason"])

        print("\n  ── 答案 " + "─" * 66)
        for ln in r["answer"].split("\n"):
            print("  " + ln)

        c = r["citation"]
        print("\n  ── 出处核查 " + "─" * 62)
        print("  模型写的出处：%s" % ("、".join(c["cited"]) if c["cited"] else "（没写）"))
        print("  材料里真有的：%s" % "、".join(c["real"]))
        print("  核查结论：%s" % c["verdict"])
        print()

    if len(queries) > 1:
        print("=" * 76)
        print("本题组共用 %d token。按 flash 的价格，成本不到一分钱。" % total_token)
        print("=" * 76)


if __name__ == "__main__":
    main()
