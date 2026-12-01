# -*- coding: utf-8 -*-
"""
B 版：先召回、再精排（rerank）。

两步走，这也是工业界 RAG 的标准结构：
    召回（A 版，字面 IDF）：从 132 块里粗挑 6 个候选，要快、要便宜
    精排（大模型）：读这 6 段，判断哪一段真的回答了问题

为什么必须两步：
    只做召回 -> 关键词密度高但没答案的段落会排第一（公文抬头、页脚推荐位）
    只做精排 -> 132 块每块发一次，一次提问要几十次调用，太贵

用法：
    .venv\\Scripts\\python.exe search_rerank.py          # 跑一组预设问题
    .venv\\Scripts\\python.exe search_rerank.py 你的问题
"""
import json
import os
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
RECALL = 6     # 召回几个候选给模型看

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


def rerank(client, query, cands):
    """把候选块编号发给模型，让它选一个。返回 (编号, 理由)，出错返回 (0, 错误)"""
    parts = []
    for i, (score, r) in enumerate(cands, 1):
        txt = r["text"].replace("\n", " ")[:300]
        parts.append("%d. 【%s 第%d页】%s" % (i, r["doc_no"], r["page"], txt))

    prompt = (
        "问题：%s\n\n"
        "候选政策片段：\n%s\n\n"
        "哪一段能直接回答这个问题？判断标准：段落里必须有答案本身，"
        "只是出现相同的关键词不算。\n"
        "只输出一行 JSON，不要解释：{\"编号\": 数字, \"理由\": \"不超过20字\"}\n"
        "如果没有任何一段能回答，编号填 0。"
    ) % (query, "\n\n".join(parts))

    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "你是严格的政策检索评估员。只输出 JSON。"},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        max_tokens=120,
        extra_body={"thinking": {"type": "disabled"}},
    )
    text = (resp.choices[0].message.content or "").strip()
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        obj = json.loads(text)
        return int(obj.get("编号", 0)), str(obj.get("理由", ""))
    except Exception:
        return -1, "解析失败：" + text[:40]


def main():
    recs = load()
    df = build_idf(recs)
    N = len(recs)
    client = OpenAI(api_key=load_key(), base_url=BASE_URL)

    queries = [" ".join(sys.argv[1:])] if len(sys.argv) > 1 else TRIALS
    print("知识库 %d 块，召回 %d 个候选交给模型精排\n" % (N, RECALL))

    for q in queries:
        top, _ = search(q, recs, df, N, top=RECALL)
        print("=" * 74)
        print("问：" + q)
        print("=" * 74)

        if not top:
            print("  召回阶段就没命中，直接拒答。\n")
            continue

        s0, r0 = top[0]
        print("  A版第一名（只看字面）：%.0f%%  %s 第%d页" % (s0 * 100, r0["doc_no"], r0["page"]))
        print("    %s..." % r0["text"].replace("\n", " ")[:76])

        idx, why = rerank(client, q, top)
        if idx == 0:
            print("\n  B版精排：都没有直接答案 -> 应当拒答")
            print("    理由：%s" % why)
        elif 1 <= idx <= len(top):
            sc, rr = top[idx - 1]
            print("\n  B版精排：候选 %d  %s 第%d页" % (idx, rr["doc_no"], rr["page"]))
            print("    %s" % rr["text"].replace("\n", " ")[:150])
            print("    理由：%s" % why)
            if idx != 1:
                print("    -> 和 A 版结论不同，A 版排错了")
        else:
            print("\n  B版精排：输出异常（%s）" % why)
        print()


if __name__ == "__main__":
    main()
