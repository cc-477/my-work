# -*- coding: utf-8 -*-
"""
第 2 课：一道题，拆成 6 步。
每一步只改一个字符，改完跑一次，看输出变了没有。

规则：
    1. 先原样跑一次，看清楚输出
    2. 按注释提示改那一行（只改标着「← 改这里」的行）
    3. Ctrl+S 保存，再跑一次，对比输出
    4. 改坏了不要紧，改回来就行

跑：
    .venv\\Scripts\\python.exe rag_lesson2.py
"""
import json

recs = json.load(open("data/rag_chunks.json", encoding="utf-8"))

print("=" * 56)
print("第 1 步：这行已经写好了，什么都别改，先跑一次")
print("=" * 56)
print(recs[3]["id"])
print("    ↑ 意思是：拿第 3 号袋子，抠下 id 那一格")
print()


print("=" * 56)
print("第 2 步：把下面这行的 3 改成 7，保存后重跑")
print("=" * 56)
print(recs[7]["id"])          # ← 改这里，把 3 改成 7
print("    ↑ 应该变成另一个编号了。这说明方括号里的数字 = 选哪个袋子")
print()


print("=" * 56)
print("第 3 步：把下面这行的 \"id\" 改成 \"page\"，保存后重跑")
print("=" * 56)
print(recs[3]["page"])          # ← 改这里，把 id 改成 page
print("    ↑ 输出变成一个数字。说明引号里的字 = 抠哪个标签")
print()


print("=" * 56)
print("第 4 步：两个一起改，要「第 20 号袋子的文号」")
print("=" * 56)
print(recs[20]["doc_no"])          # ← 改这里，3 改成 20，id 改成 doc_no
print("    ↑ 应该打出 豫政办〔2025〕xx号 这种")
print()


print("=" * 56)
print("第 5 步：把 [\"id\"] 整个删掉，只留 recs[3]，保存后重跑")
print("=" * 56)
print(recs[3])          # ← 改这里，删掉 ["id"]
print("    ↑ 会打出一大坨。那就是整个袋子，五个标签全在里面")
print()


print("=" * 56)
print("第 6 步：要正文 —— 标签名叫 text（别加引号以外的符号）")
print("=" * 56)
print(recs[3]["text"])          # ← 改这里，id 改成 text
print("    ↑ 打出第 3 号袋子里的政策原文")
print()
