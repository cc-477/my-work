# -*- coding: utf-8 -*-
"""
A 版检索：字面重叠（不用向量、不花钱、不联网）。

原理很朴素：
    把问题切成两字一组（bigram），把每个知识块也切成两字一组，
    数一下「问题里的词组，有多少在块里出现过」。覆盖率高的排前面。

    「河南省人工智能产业规模」
    -> 河南/南省/省人/人工/工智/智能/能产/产业/业规/规模

为什么先做这个版本：
    它一定会露出破绽 —— 换个说法就搜不到。看到破绽，才明白
    embedding（B 版）到底解决了什么问题。光听概念记不住。

用法：
    .venv\\Scripts\\python.exe search_chunks.py            # 跑一组预设问题
    .venv\\Scripts\\python.exe search_chunks.py 你的问题    # 问一个
"""
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHUNKS = os.path.join(HERE, "data", "rag_chunks.json")

# 预设问题：前 3 个库里明确有答案，第 4 个库里根本没有，第 5 个换了说法
TRIALS = [
    "河南省人工智能产业规模的目标是多少",
    "郑州数据交易中心交易额要达到多少",
    "对算力设施建设有什么支持政策",
    "河南省高考录取分数线是多少",
    "省里怎么支持企业用大模型",
]

# 覆盖率低于这个值，判定为「库里没找到」
MIN_SCORE = 0.10


def grams(s, n=2):
    s = re.sub(r"\s+", "", s)
    return {s[i:i + n] for i in range(max(len(s) - n + 1, 0))}


def build_idf(recs):
    """统计每个两字词组在多少块里出现过。"""
    df = {}
    for r in recs:
        for g in r["_g"]:
            df[g] = df.get(g, 0) + 1
    return df


def weight(g, df, N, log=__import__("math").log):
    """IDF 权重：越常见的词组越不值钱。

    「南省」在 134 块里几乎都有 -> 权重接近 1
    「算力」只出现在十几块里      -> 权重高
    「高考」一块都没有            -> 权重最高，但块里也没有，所以不贡献得分

    这就是为什么问「河南省高考分数线」拿到 17% 是假命中：
    它命中的全是「河南」「南省」这种到处都有的词。
    """
    return log((N + 1) / (df.get(g, 0) + 1)) + 1


def load():
    with open(CHUNKS, "r", encoding="utf-8") as f:
        recs = json.load(f)
    for r in recs:
        r["_g"] = grams(r["text"])
    return recs


def search(query, recs, df, N, top=3):
    qg = grams(query)
    if not qg:
        return [], 0
    total = sum(weight(g, df, N) for g in qg)
    scored = []
    for r in recs:
        inter = qg & r["_g"]
        if not inter:
            continue
        w = sum(weight(g, df, N) for g in inter)
        scored.append((w / total, r))
    scored.sort(key=lambda x: -x[0])
    return scored[:top], len(qg)


def show(query, recs, df, N):
    print("=" * 74)
    print("问：" + query)
    print("=" * 74)
    top, n_gram = search(query, recs, df, N)
    if not top:
        print("  一块都没命中。库里大概没有相关内容。\n")
        return

    for i, (score, r) in enumerate(top, 1):
        print("  %d. 得分 %.0f%%   %s 第%d页" % (i, score * 100, r["doc_no"], r["page"]))
        snippet = r["text"].replace("\n", " ")[:110]
        print("     %s..." % snippet)
    best = top[0][0]
    if best < MIN_SCORE:
        print("\n  [!] 最高只有 %.0f%%，低于 %d%% —— 判定为库里没有，应该拒答。"
              % (best * 100, MIN_SCORE * 100))
    print()


def main():
    recs = load()
    df = build_idf(recs)
    N = len(recs)
    print("知识库：%d 块，不同词组 %d 个\n" % (N, len(df)))
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]), recs, df, N)
    else:
        for q in TRIALS:
            show(q, recs, df, N)


if __name__ == "__main__":
    main()
