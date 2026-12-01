# -*- coding: utf-8 -*-
"""
用大模型给 66 个岗位名称分类 —— API 从"聊天"变成"干活"的第一个真实任务。

做的事：
    读 66 条岗位名称  ->  逐条发给模型  ->  模型归入 4 类之一  ->  存成 CSV
    最后和 Excel 里你自己标的「岗位族」对一遍，算一致率。

为什么要做这个：
    岗位名称很脏，比如「FDE/AI现场应用工程师（上市/双休）」、
    「高薪诚聘AI Agent产品经理FDE合伙人」。
    括号里的营销词、中英混写，规则写不全，这正是模型擅长的事。

用法（在项目目录里）：
    .venv\\Scripts\\python.exe extract_jobs.py          # 跑全部 66 条
    .venv\\Scripts\\python.exe extract_jobs.py 5        # 只跑前 5 条试水

成本估算：66 条约 2 万 token，几分钱。跑之前有数。

四条工程习惯，这个脚本里都有，以后写别的也照这个来：
    1. 先小样本试水，再全量跑（用命令行参数控制）
    2. temperature=0，要可复现的结果
    3. 解析失败不能让整个程序崩，记一条「失败」继续跑
    4. 每条结果立刻可见，不要跑完了才发现全错
"""
import json
import os
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import pandas as pd
from openai import OpenAI

HERE = os.path.dirname(os.path.abspath(__file__))
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-flash"
SRC = os.path.join(HERE, "data", "郑州AI与数据岗位薪酬明细 副本.xlsx")
OUT = os.path.join(HERE, "data", "jd_模型分类.csv")

# 四类是固定的，和 Excel 里「岗位族」那列完全一致，这样才能对比
CATS = ["数据分析类", "AI 应用类", "数据运营类", "数据开发类"]


def norm(s):
    """把字符串压成可比较的形式：去掉所有空白、统一小写。
    为什么需要它：模型会写「AI应用类」，而 Excel 里是「AI 应用类」，差一个空格。
    这种差异不是模型错了，是校验写得太死。归一化之后再比，才是正确做法。"""
    return re.sub(r"\s+", "", str(s)).lower()


CAT_LOOKUP = {norm(c): c for c in CATS}

SYSTEM_PROMPT = """你是招聘岗位分类助手。把岗位名称归入下面四类中的一类。

分类定义：
- 数据分析类：以 SQL/Excel/BI/报表/指标/业务分析、看板搭建为核心职责
- AI 应用类：把大模型能力落地到业务，含 Agent 开发、RAG、FDE 部署交付、AI 产品与解决方案、智能体应用
- 数据运营类：数据标注、内容审核、用户/活动运营、数据质量维护等偏执行与运营的工作
- 数据开发类：数据仓库、ETL、数仓建模、大数据平台、后端/全栈数据工程

规则：
1. 只能从这四类里选一个，不许自创第五类。
2. 岗位名称里常混着营销词（如"高薪诚聘""上市""双休"），忽略它们，只看岗位实质。
3. 判断不了时，选最接近的一类，不要拒答。

只输出一行 JSON，不要任何解释、不要代码块标记：
{"类别":"四类之一","理由":"不超过15字"}"""


def load_key():
    for raw in open(os.path.join(HERE, ".env"), "r", encoding="utf-8-sig"):
        s = raw.strip()
        if s.startswith("DEEPSEEK_API_KEY"):
            return s.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(".env 里没有 DEEPSEEK_API_KEY")


def classify(client, name):
    """发一次请求，返回 (类别, 理由)。失败返回 (失败原因, "")"""
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "岗位名称：" + name},
            ],
            temperature=0,
            max_tokens=150,
            extra_body={"thinking": {"type": "disabled"}},
        )
        text = (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return ("调用失败", str(e)[:60])

    # 模型有时候会多包一层 ```json，先把反引号去掉
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        obj = json.loads(text)
        cat = str(obj.get("类别", "")).strip()
        why = str(obj.get("理由", "")).strip()
    except Exception:
        # 解析不了就退一步用正则硬抓，别直接放弃
        m = re.search(r'"类别"\s*:\s*"([^"]+)"', text)
        cat = m.group(1).strip() if m else ""
        why = "正则兜底"

    # 归一化之后再查：模型写的「AI应用类」能对上 Excel 的「AI 应用类」
    cat = CAT_LOOKUP.get(norm(cat), cat)
    if cat not in CATS:
        return ("类别不合规", (str(cat) + " | " + text)[:60])
    return (cat, why)


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None

    df = pd.read_excel(SRC, sheet_name=0)
    names = df["岗位名称"].astype(str).tolist()
    human = df["岗位族"].astype(str).tolist()
    if limit:
        names, human = names[:limit], human[:limit]

    print("=" * 66)
    print("  用模型给岗位名称分类   共 %d 条" % len(names))
    print("=" * 66)

    client = OpenAI(api_key=load_key(), base_url=BASE_URL)

    rows = []
    t0 = time.time()
    for i, (name, h) in enumerate(zip(names, human), 1):
        cat, why = classify(client, name)
        rows.append({"岗位名称": name, "人工分类": h, "模型分类": cat, "理由": why})
        mark = "  " if cat == h else "≠ "
        print("%s[%2d/%d] %-34s -> %s" % (mark, i, len(names), name[:34], cat))
        if why and cat in ("调用失败", "类别不合规"):
            print("            %s" % why)

    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False, encoding="utf-8-sig")

    ok = out["模型分类"].isin(CATS)
    # 比对时两边都归一化，不然一个空格就能让准确率凭空掉一半
    same = (out["模型分类"].map(norm) == out["人工分类"].map(norm)) & ok
    print("\n" + "=" * 66)
    print("  用时 %.1f 秒   已存 %s" % (time.time() - t0, os.path.basename(OUT)))
    print("  成功分类 %d / %d" % (ok.sum(), len(out)))
    print("  与人工标签一致 %d / %d  = %.0f%%" % (same.sum(), len(out), 100.0 * same.sum() / len(out)))
    print("=" * 66)

    print("\n  模型分类分布：")
    for k, v in out["模型分类"].value_counts().items():
        print("    %-10s %d" % (k, v))

    diff = out[ok & ~same]
    if len(diff):
        print("\n  不一致的 %d 条（这就是 badcase 素材，逐条想清楚谁对）：" % len(diff))
        for _, r in diff.head(12).iterrows():
            print("    人工 %-8s | 模型 %-8s | %s" % (r["人工分类"], r["模型分类"], r["岗位名称"][:30]))
            print("             模型理由：%s" % r["理由"])


if __name__ == "__main__":
    main()
