# -*- coding: utf-8 -*-
"""
体检 rag_data/ 里的政策 PDF。

查四件事：
    1. 能不能打开
    2. 有多少页
    3. 有没有文字层（扫描图的话抽不出字，白下）
    4. 正文里写的文号是什么 —— 和预期比对，确认没下错文件

用法：.venv\\Scripts\\python.exe check_pdfs.py
"""
import glob
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from pypdf import PdfReader

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "rag_data")

# 预期文号：从清单里来，用来核对 PDF 正文
EXPECT = [
    ("十四五”数字经济和信息化发展规划", "豫政〔2021〕51号"),
    ("人工智能+”行动计划", "豫政办〔2024〕64号"),
    ("数据要素市场培育行动方案", "豫政办〔2025〕15号"),
    ("人工智能赋能新型工业化", "豫政办〔2025〕45号"),
    ("数字经济高质量发展若干政策措施", "豫政办〔2026〕16号"),
]

# 文号在 PDF 里可能被拆成多段、夹空格，所以用宽松正则
DOC_NO = re.compile(r"豫\s*政\s*(办)?\s*[〔\[（(]\s*(\d{4})\s*[〕\]）)]\s*(\d+)\s*号")


def expect_for(name):
    for kw, no in EXPECT:
        if kw in name:
            return no
    return "（清单里没登记）"


def main():
    files = sorted(glob.glob(os.path.join(DATA, "*.pdf")))
    if not files:
        print("rag_data 里没有 PDF。先把文件存进来。")
        return

    print("=" * 78)
    print("  PDF 体检   共 %d 个文件" % len(files))
    print("=" * 78)

    for i, p in enumerate(files, 1):
        name = os.path.basename(p)
        size_kb = os.path.getsize(p) // 1024
        print("\n[%d] %s" % (i, name[:52]))
        print("    体积 %d KB" % size_kb)

        try:
            r = PdfReader(p)
            n = len(r.pages)
            print("    页数 %d" % n)
        except Exception as e:
            print("    打不开：%s" % e)
            continue

        # 抽前 3 页，文号一般在标题下方
        text = ""
        for pg in r.pages[:3]:
            text += (pg.extract_text() or "")

        chars = len(text)
        if chars < 50:
            print("    文字层：几乎没有（%d 字）-> 可能是扫描图，抽不出文本" % chars)
            print("    处理：这份要重新存，确认是「文字版 PDF」而不是图片")
            continue
        print("    文字层：有（前3页共 %d 字）" % chars)

        found = DOC_NO.findall(text)
        if found:
            seen = []
            for ban, year, num in found:
                no = "豫政办〔%s〕%s号" % (year, num) if ban else "豫政〔%s〕%s号" % (year, num)
                if no not in seen:
                    seen.append(no)
            print("    正文文号：%s" % "、".join(seen))
        else:
            print("    正文文号：没抽到（可能排版把字拆开了，打开 PDF 人工看一眼）")

        exp = expect_for(name)
        if found:
            got = set()
            for ban, year, num in found:
                got.add(("豫政办〔%s〕%s号" % (year, num)) if ban else ("豫政〔%s〕%s号" % (year, num)))
            mark = "一致" if exp in got else "不一致，需人工确认"
        else:
            mark = "待人工确认"
        print("    预期文号：%s   -> %s" % (exp, mark))

    print("\n" + "=" * 78)


if __name__ == "__main__":
    main()
