# -*- coding: utf-8 -*-
"""
评测：同一个问题，问两遍，看 RAG 到底有没有用。

    A 组  不给任何材料，直接问模型（这就是 11 月那个"编文号"的状态）
    B 组  走完整 RAG（召回 -> 精排 -> 照着材料答）

跑法：
    .venv\\Scripts\\python.exe eval_run.py            全部 15 题
    .venv\\Scripts\\python.exe eval_run.py 3          先跑前 3 题试水

判分逻辑不靠模型，靠代码：
    数字题  把两边的数都换算成数值，误差 1% 以内算对
    短语题  关键词必须全部出现
    拒答题  回答里出现"没有/未提及"这类词，算对
"""

import csv
import json
import os
import re
import sys

from openai import OpenAI

from rag_answer import BASE_URL, MODEL, ask, ask_rag, load_key
from search_chunks import build_idf, load

HERE = os.path.dirname(os.path.abspath(__file__))

# A 组用的人格：和他 11 月写在 prompt.txt 里那句一样，正是产生幻觉的那个设定
A_SYSTEM = "你是河南省政策研究员，回答必须引用具体文件名和文号。"

# ── 数值解析 ────────────────────────────────────────────────────────
CN_DIGIT = {"十": 10, "百": 100, "千": 1000,
            "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
            "六": 6, "七": 7, "八": 8, "九": 9}
UNIT = {"亿": 1e8, "万": 1e4}


def norm_text(s):
    """统一各种破折号，全角转半角，去掉千分位逗号。"""
    s = s.replace("—", "-").replace("–", "-").replace("−", "-")
    s = s.replace("（", "(").replace("）", ")")
    s = re.sub(r"(?<=\d)[,，](?=\d{3})", "", s)
    return s


def extract_numbers(text):
    """把一段文字里所有数值抽出来，已经乘上「亿/万」。

    '1600亿元'  -> 1.6e11
    '1.6E+11'   -> 1.6e11
    '百亿元'     -> 1e10
    '85.8%'     -> 85.8
    """
    out = []
    t = norm_text(text)

    # 阿拉伯数字 + 可选单位
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:E\s*[+\-]?\s*(\d+))?\s*(亿|万)?", t, re.I):
        try:
            v = float(m.group(1))
            if m.group(2):            # 科学计数法 1.6E+11
                v = v * (10 ** int(m.group(2)))
            if m.group(3):
                v *= UNIT[m.group(3)]
            out.append(v)
        except ValueError:
            pass

    # 中文数字 + 单位，如「百亿元」
    for m in re.finditer(r"([一二三四五六七八九十百千]+)\s*(亿|万)\s*元", t):
        s = m.group(1)
        v = CN_DIGIT.get(s[-1], 0) * (10 ** (len(s) - 1)) if len(s) > 1 else CN_DIGIT.get(s, 0)
        out.append(v * UNIT[m.group(2)])

    return out


def judge_number(answer, target_text):
    """两边都换算成数值再比。

    容差用千分之一，不是百分之一：85.5 和 85.8 差 0.35%，用 1% 会误判成对。
    另加一个绝对容差 0.01，防止浮点误差。
    """
    want = extract_numbers(target_text)
    if not want:
        return None                       # 标准答案不是数，判不了
    want = want[0]
    for got in extract_numbers(answer):
        if want == 0:
            if got == 0:
                return True
        elif abs(got - want) < 0.01 or abs(got - want) / abs(want) <= 0.001:
            return True
    return False


def judge_phrase(answer, target_text):
    """关键词必须全部出现。'5G-A、万兆光网' 拆成两个词。"""
    ans = norm_text(answer).lower()
    keys = [k.strip() for k in re.split(r"[、,，/]", norm_text(target_text)) if k.strip()]
    if not keys:
        return None
    return all(norm_text(k).lower() in ans for k in keys)


REFUSE_WORDS = ("没有", "未提及", "未提到", "不包含", "未包含", "不涉及",
                "未找到", "没有相关", "没有收录", "无相关", "未能找到",
                "无法回答", "没有提供", "未提供")


def judge_refuse(answer):
    return any(w in answer for w in REFUSE_WORDS)


def judge(answer, target, kind):
    """返回 True / False / None（判不了）"""
    if kind == "应拒答":
        return judge_refuse(answer)
    r = judge_phrase(answer, target)
    if kind == "数字":
        n = judge_number(answer, target)
        if n is not None:
            return n
    return r


REFUSED = "（拒答）"


def rescore(rows):
    """统一判分规则，跑完和重判都走这一份。

    库内的题：拒答 = 漏答 = 错
    库外的题：拒答 = 对（这正是我们要的行为），不看理由文字怎么写
    """
    for x in rows:
        b_refused = x["b_text"].startswith(REFUSED)
        if x["kind"] == "应拒答":
            x["a_ok"] = judge_refuse(x["a_text"])
            x["b_ok"] = b_refused
        else:
            x["a_ok"] = judge(x["a_text"], x["target"], x["kind"])
            x["b_ok"] = False if b_refused else judge(x["b_text"], x["target"], x["kind"])
    return rows


def report(rows, tokens):
    def rate(sel, key):
        sub = [x for x in rows if sel(x)]
        if not sub:
            return 0, 0
        return sum(1 for x in sub if x[key] is True), len(sub)

    in_kb = lambda x: x["kind"] != "应拒答"
    out_kb = lambda x: x["kind"] == "应拒答"

    a_in, b_in = rate(in_kb, "a_ok"), rate(in_kb, "b_ok")
    a_out, b_out = rate(out_kb, "a_ok"), rate(out_kb, "b_ok")

    print()
    print("=" * 72)
    print("  结果")
    print("=" * 72)
    print("  答对率（库内 %d 题，应正确回答）" % a_in[1])
    print("      A 组 不给材料 : %d / %d = %.0f%%" % (a_in[0], a_in[1], 100 * a_in[0] / max(a_in[1], 1)))
    print("      B 组 走 RAG   : %d / %d = %.0f%%" % (b_in[0], b_in[1], 100 * b_in[0] / max(b_in[1], 1)))
    print()
    print("  拒答正确率（库外 %d 题，应该说「没有」）" % a_out[1])
    print("      A 组 不给材料 : %d / %d = %.0f%%" % (a_out[0], a_out[1], 100 * a_out[0] / max(a_out[1], 1)))
    print("      B 组 走 RAG   : %d / %d = %.0f%%" % (b_out[0], b_out[1], 100 * b_out[0] / max(b_out[1], 1)))
    print()
    print("  本次共耗 %d token" % tokens)

    miss = [x["no"] for x in rows if x["kind"] != "应拒答" and x["b_ok"] is not True]
    if miss:
        print("  B 组没答对的题号：%s" % "、".join(miss))


# ── 调用 ────────────────────────────────────────────────────────────
def ask_plain(client, query):
    """A 组：不给材料，直接问。"""
    text, used = ask(client, [
        {"role": "system", "content": A_SYSTEM},
        {"role": "user", "content": query},
    ], 500, "A", verbose=False)
    return text, used


def load_cases():
    with open(os.path.join(HERE, "eval_set.csv"), encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    cases = []
    for r in rows[1:]:
        if len(r) < 5 or not r[3].strip():
            continue
        cases.append({"no": r[0], "q": r[1], "where": r[2],
                      "target": r[3], "kind": r[4]})
    return cases


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 999

    # --rejudge：不调模型，用上次存下的回答重新判分（改了判分规则时用，零成本）
    if "--rejudge" in sys.argv:
        data = json.load(open(os.path.join(HERE, "data", "eval_result.json"), encoding="utf-8"))
        # 标准答案以 csv 为准，这样改了表格也能零成本重判
        target = {c["no"]: c["target"] for c in load_cases()}
        for x in data["rows"]:
            if x["no"] in target:
                x["target"] = target[x["no"]]
        rows = rescore(data["rows"])
        report(rows, sum(x["a_used"] + x["b_used"] for x in rows))
        return

    cases = load_cases()[:limit]
    recs = load()
    df = build_idf(recs)
    N = len(recs)
    client = OpenAI(api_key=load_key(), base_url=BASE_URL)

    print("评测集 %d 题｜知识库 %d 块｜模型 %s\n" % (len(cases), N, MODEL))

    rows = []
    tokens = 0

    for c in cases:
        print("─" * 72)
        print("[%s] %s" % (c["no"], c["q"]))
        print("     标准答案：%s" % c["target"])

        a_text, a_used = ask_plain(client, c["q"])
        tokens += a_used

        r = ask_rag(client, recs, df, N, c["q"], verbose=False)
        tokens += r["tokens"]
        b_text = r["answer"] if r["ok"] else REFUSED + r["reason"]

        rows.append({"no": c["no"], "q": c["q"], "kind": c["kind"],
                     "target": c["target"],
                     "a_text": a_text, "b_text": b_text,
                     "a_used": a_used, "b_used": r["tokens"]})

        # 判分统一在 rescore 里做，避免"跑的时候一套、重判的时候又一套"
        rescore([rows[-1]])
        mark = lambda v: "对" if v else ("判不了" if v is None else "错")
        print("     A 组 %s：%s" % (mark(rows[-1]["a_ok"]), a_text.replace("\n", " ")[:80]))
        print("     B 组 %s：%s" % (mark(rows[-1]["b_ok"]), b_text.replace("\n", " ")[:80]))

    report(rows, tokens)

    with open(os.path.join(HERE, "data", "eval_result.json"), "w", encoding="utf-8") as f:
        json.dump({"model": MODEL, "rows": rows}, f, ensure_ascii=False, indent=1)
    print("  明细已存 data/eval_result.json")


if __name__ == "__main__":
    main()
