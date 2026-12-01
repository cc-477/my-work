# -*- coding: utf-8 -*-
"""
把 rag_data/ 里的政策 PDF 切成知识块。

为什么要切：
    模型一次能读的字有上限，整份 3 万字的规划塞不进去。
    所以先把文档切成小块，提问时只挑最相关的几块喂给模型 —— 这就是 RAG。

三条铁律（每一条都是为了后面能查错）：
    1. 只在句末断开。按字数硬切会把一句话拦腰截断，检索出来读不懂。
    2. 块与块重叠 50 字。防止一个关键句刚好卡在切割点上，两边都不完整。
    3. 每块必须带 source 和 page。模型答了但说不出出处，等于没用
       （你 badcase 表里 D 类错误就是这个问题）。

用法：.venv\\Scripts\\python.exe build_chunks.py
产出：data/rag_chunks.json
"""
import glob
import json
import os
import random
import re
import sys
import unicodedata

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from pypdf import PdfReader

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "rag_data")
OUT = os.path.join(HERE, "data", "rag_chunks.json")

SIZE = 500      # 每块目标字数
OVERLAP = 50    # 相邻块重叠字数

DOC_NO = re.compile(r"豫\s*政\s*办?\s*[〔\[]\s*\d{4}\s*[〕\]]\s*\d+\s*号")

# 部首补充区（U+2E80-2EFF）里出现过的字符，NFKC 不管，只能手工映射
RADICAL_FIX = {
    "⺠": "民", "⻚": "页", "⻔": "门", "⻓": "长", "⻢": "马",
    "⻉": "贝", "⻅": "见", "⻋": "车", "⻛": "风", "⻜": "飞",
    "⻝": "食", "⻩": "黄", "⻬": "齐", "⻮": "齿", "⻰": "龙",
    "⻣": "骨", "⻆": "角",
}

# 网站导航/页脚关键词：短行里出现两个以上，判定为导航
NAV_KW = (
    "首页", "省政府", "要闻动态", "政务公开", "政务服务", "互动交流",
    "网站地图", "关于我们", "联系我们", "主办", "协办",
    "河南日报", "大河网络", "国家部委", "省直有关单位", "市县区政府",
    "打印本页", "关闭窗口", "分享到", "无障碍", "字体：",
    "登录", "注册", "适老模式", "EN",
    # 页脚第二波：打印网页存 PDF 时，页末会带上备案信息和「相关阅读」推荐位
    "政府网站标识码", "备案序号", "豫ICP", "郑公备",
    "关闭当前页面", "扫一扫", "相关阅读",
)


def is_nav(line):
    """长行不判（正文里也可能出现'政务公开'），只拦短而密集的导航行。"""
    if len(line) > 120:
        return False
    return sum(1 for k in NAV_KW if k in line) >= 2


# 绝对页脚词：这几个词在政策正文里绝不会出现，命中任意一个就该删，
# 不受行长度限制。踩过的坑：整页页脚被 PDF 抽成一行，长度超 120，
# 被 is_nav 的"长行不判"放过了，结果成了假命中。
HARD_JUNK = (
    "政府网站标识码", "网站标识码", "豫ICP备", "郑公备",
    "关闭当前页面", "扫一扫在手机打开", "相关阅读",
    # 推荐位标题列表：网页末尾的"政策解读""一图读懂"推荐，正文不会这么写
    "政策解读", "一图读懂",
)


def is_junk_line(s):
    """不管长短，命中即删。"""
    if any(k in s for k in HARD_JUNK):
        return True
    # 友情链接：一行里三四个竖线分隔的机构名，正文不会有这种排版
    if s.count("|") >= 3 and len(s) < 400:
        return True
    return False


def clean(t):
    """清理 PDF 抽出来的文本。

    两个坑，都实测踩到过：
      1. 康熙部首：PDF 字体子集常把「人民」抽成「⼈⺠」（U+2F08/U+2EA0）。
         人眼看着差不多，但字符串比对完全不相等 ——
         用户搜「人民政府」永远匹配不到「⼈⺠政府」，检索直接失效。
         U+2F00-2FDF 区用 NFKC 能自动转；U+2E80-2EFF 区 NFKC 不管，得手工补。
      2. 网站导航：PDF 是打印网页存下来的，每份最后一页都是
         「关于我们 | 联系我们 | 网站地图 主办：……」这种页脚，必须删掉，
         否则检索时会被当成正文喂给模型。
    """
    # 只转康熙部首区，不用全局 NFKC —— 全局 NFKC 会把中文全角逗号「，」
    # 也变成半角「,」，正文读起来会很怪，而且没必要动它。
    t = "".join(
        unicodedata.normalize("NFKC", c) if 0x2F00 <= ord(c) <= 0x2FDF else c
        for c in t
    )
    for a, b in RADICAL_FIX.items():
        t = t.replace(a, b)
    t = t.replace("\r", "")
    t = re.sub(r"[ \t\u3000]+", " ", t)

    lines = []
    for ln in t.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if re.fullmatch(r"\d{1,3}", s):      # 纯数字行 = 页码
            continue
        if is_junk_line(s):                  # 绝对页脚 / 友情链接，不看长短
            continue
        if is_nav(s):                        # 网站导航行
            continue
        lines.append(s)
    return "\n".join(lines)


def split_text(text, size=SIZE, overlap=OVERLAP):
    """按句末断开，带重叠。"""
    n = len(text)
    if n <= size:
        return [text] if text.strip() else []

    out = []
    start = 0
    while start < n:
        end = min(start + size, n)
        if end < n:
            # 从块尾往回逐字找最近的句末标点，找到就断在那儿。
            # 最多退到 180 字（块不能太短），退不到才硬切。
            floor = start + min(180, size // 2)
            p = end
            while p > floor:
                if text[p - 1] in "。；！？\n":
                    break
                p -= 1
            if p > floor:
                end = p
        piece = text[start:end].strip()
        if piece:
            out.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return out


def main():
    files = sorted(glob.glob(os.path.join(DATA, "*.pdf")))
    if not files:
        raise SystemExit("rag_data 里没有 PDF。")

    records = []
    print("=" * 72)
    print("  切块    %d 份文件" % len(files))
    print("=" * 72)

    for p in files:
        name = os.path.basename(p)
        m = DOC_NO.search(name)
        doc_no = m.group(0).replace(" ", "") if m else name[:20]
        try:
            reader = PdfReader(p)
        except Exception as e:
            print("%-46s 打不开：%s" % (doc_no, e))
            continue

        cnt = 0
        for page_no, page in enumerate(reader.pages, 1):
            text = clean(page.extract_text() or "")
            for k, piece in enumerate(split_text(text)):
                piece = piece.strip()
                # 太短的块没有检索价值，而且残留的推荐位标题往往就几个字
                if len(piece) < 40:
                    continue
                records.append({
                    "id": "%s#p%d#%d" % (doc_no, page_no, k),
                    "doc_no": doc_no,
                    "source": name,
                    "page": page_no,
                    "text": piece,
                })
                cnt += 1
        print("%-40s %2d 页 -> %3d 块" % (doc_no[:40], len(reader.pages), cnt))

    if not records:
        raise SystemExit("一块都没切出来，检查 PDF 是否有文字层。")

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)

    lens = [len(r["text"]) for r in records]
    print("\n" + "-" * 72)
    print("  总块数 %d    平均 %d 字    最短 %d    最长 %d"
          % (len(records), sum(lens) // len(lens), min(lens), max(lens)))
    print("  已存 %s（%.0f KB）" % (os.path.relpath(OUT, HERE), os.path.getsize(OUT) / 1024))

    # 抽 5 条看有没有拦腰截断 —— 结尾应该落在句号/问号这类标点上
    print("\n  抽查 5 块（看结尾是不是断在句子中间）：")
    for r in random.sample(records, min(5, len(records))):
        head = r["text"][:46].replace("\n", " ")
        tail = r["text"][-30:].replace("\n", " ")
        last = r["text"].strip()[-1]
        flag = "OK" if last in "。；！？：）】”" else "注意"
        print("\n    [%s] %s 第%d页  %d字  %s" % (r["doc_no"], "", r["page"], len(r["text"]), flag))
        print("      开头：%s..." % head)
        print("      结尾：...%s" % tail)

    print("\n" + "=" * 72)


if __name__ == "__main__":
    main()
