# -*- coding: utf-8 -*-
"""
综合练习：12 题，三组。
    A 组  知识块（今天学的）
    B 组  pandas（上周学的）
    C 组  SQL（第一周学的）

三条规则：
    1. 每题把 ____ 换成表达式，别改注释、别改别的行
    2. 改完一定按 Ctrl+S 保存，再跑
    3. 报错的行号就是进度条：报错在第 40 行，说明 40 行之前的题都过了

跑：
    .venv\\Scripts\\python.exe practice_mixed.py
"""
import json
import sqlite3

import pandas as pd

print("=" * 60)
print("  A 组：知识块")
print("=" * 60)

recs = json.load(open("data/rag_chunks.json", encoding="utf-8"))


# ── 第 1 题 ────────────────────────────────────────────
# 打印第 10 块的编号（编号存在 ["id"] 里）
# 形状：recs[索引]["键名"]
print("1. 第 10 块的编号：",recs[10]["id"])


# ── 第 2 题 ────────────────────────────────────────────
# 数一数有几块来自「豫政办〔2026〕16号」
# 每一块的文号存在 r["doc_no"] 里，判断它等不等于 "豫政办〔2026〕16号"
# 跟昨天第 4 题一模一样的结构：循环 + 判断 + 计数
cnt = 0
for r in recs:
    if r["doc_no"]=="豫政办〔2026〕16号":
        cnt=cnt+1
print("2. 来自 16号文件的块：", cnt, "个")


# ── 第 3 题（新知识：找出最大的那个）──────────────────────
# 找出字数最多的一块，打印它的编号和字数
# 思路已经在下面写好了，你只需要补那个 if：
#    先假定第一块最长（best），然后一块一块比，谁更长就换成谁
best = recs[0]
for r in recs:
    if len(r["text"])>len(best["text"]): best = r
print("3. 最长的一块：", best["id"], "，共", len(best["text"]), "字")


# ── 第 4 题（新知识：切片）──────────────────────────────
# 只打印第 10 块正文的前 50 个字
# 切片写法：字符串[开始:结束]，从 0 开始数；省略开始就是从头
print("4. 第 10 块开头：",recs[10]["text"][:50])


print()
print("=" * 60)
print("  B 组：pandas")
print("=" * 60)

d = pd.read_csv("data/jd_real_clean.csv")


# ── 第 5 题 ────────────────────────────────────────────
# 这张表几行几列？形状存在 .shape 里
print("5. 表格形状：",d.shape )


# ── 第 6 题 ────────────────────────────────────────────
# 有几条是「应届可投」的？
# 列名就叫 "应届可投"，取值是 "是" 或 "否"
# 步骤：先筛出这一列等于"是"的，再数个数（.sum() 会把 True 当 1 加）
print("6. 应届可投的条数：",(d["应届可投"]=="是").sum())


# ── 第 7 题 ────────────────────────────────────────────
# 薪资下限的平均值，保留两位小数
# 列名带括号："薪资下限(K)"；求平均 .mean()；四舍五入 round(值, 2)
print("7. 薪资下限平均：",round(d["薪资下限(K)"].mean(),2))


# ── 第 8 题 ────────────────────────────────────────────
# 按「岗位类别」分组，看每类各有多少条
# 上周练过：df.groupby("列").size()
print("8. 每个岗位类别有几条：")
print(d.groupby("岗位类别").size())


print()
print("=" * 60)
print("  C 组：SQL")
print("=" * 60)

# 下面这段是建库装数据，看懂了最好，看不懂也没关系，不用改
df = pd.read_excel("data/郑州AI与数据岗位薪酬明细 副本.xlsx")
conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE jobs (公司 TEXT, 岗位 TEXT, 岗位族 TEXT, 月薪中值 REAL)")
conn.executemany(
    "INSERT INTO jobs VALUES (?,?,?,?)",
    [(str(a), str(b)[:30], str(c), float(e)) for a, b, c, e in
     zip(df["公司"], df["岗位名称"], df["岗位族"], df["月薪中值(K)"])],
)
conn.commit()


def run(sql):
    """执行一条 SQL 并打印结果。你只用管传进去的语句。"""
    rows = list(conn.execute(sql))
    for r in rows[:10]:
        print("   ", r)
    if len(rows) > 10:
        print("    ...（共 %d 行，只显示前 10 行）" % len(rows))
    print("    合计 %d 行" % len(rows))


# ── 第 9 题 ────────────────────────────────────────────
# 查出表里所有数据
# 注意：SQL 是一条字符串，要用引号包起来
print("9. 全部数据：")
run("select * from jobs")


# ── 第 10 题 ───────────────────────────────────────────
# 月薪中值超过 15 的有几条
# SQL 里大于号就是 > ，条件写在 WHERE 后面
print("10. 月薪中值 > 15：")
run("select * from jobs where 月薪中值>15" )


# ── 第 11 题 ───────────────────────────────────────────
# 按岗位族分组，数每族有几条
# 关键字：GROUP BY 分组，COUNT(*) 数行数
print("11. 每个岗位族几条：")
run("select 岗位族,count(*) from jobs group by 岗位族")


# ── 第 12 题 ───────────────────────────────────────────
# 月薪中值最高的 3 条，要看到岗位名和数字
# 关键字：ORDER BY ... DESC（从大到小），LIMIT 3
print("12. 最高的 3 条：")
run("select 岗位,月薪中值 from jobs order by 月薪中值 desc limit 3")
