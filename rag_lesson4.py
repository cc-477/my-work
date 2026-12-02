# -*- coding: utf-8 -*-
"""
第 4 课：if 是筛子，cnt 是桶

这一课只讲一件事：
    怎么在一堆块里，数出"符合条件的"有几块。

一共 5 行代码，分成三个工位。跑一遍，逐段看 print 出来的东西。
"""

import json

recs = json.load(open("data/rag_chunks.json", encoding="utf-8"))

print("=" * 68)
print("  第 0 节：先分清 = 和 ==")
print("=" * 68)
print("""
  这两种写法长得像，干的事完全相反：

     x = 5        一个等号  =   "把 5 装进 x 这个盒子"
     x == 5       两个等号  ==  "问一句：x 里面是不是 5？"（答对/错）

  以后看到 ==，就读成"是不是"。
""")

x = 5
print("  演示  x = 5        ->  现在 x 里装着", x)
print('  演示  x == 5       ->  ', x == 5, "  （True 就是「是」，False 就是「不是」）")
print('  演示  x == 7       ->  ', x == 7)
print()


print("=" * 68)
print("  第 1 节：cnt = cnt + 1 不是数学题")
print("=" * 68)
print("""
  数学里 x = x + 1 是无解的（一个数不可能等于自己加一）。
  但在 Python 里，= 不是"等于"，是"装进去"：

      右边先算出来   ->  cnt + 1
      再把结果装回左边 -> cnt

  所以 cnt = cnt + 1 的意思是：桶里的数加一，再放回桶里。
""")

cnt = 0
print("  开始：cnt =", cnt)
cnt = cnt + 1
print("  执行 cnt = cnt + 1 之后：cnt =", cnt)
cnt = cnt + 1
print("  再执行一次：cnt =", cnt)
cnt = cnt + 1
print("  再执行一次：cnt =", cnt)
print("  （每执行一次，桶里的数就多 1）")
print()


print("=" * 68)
print("  第 2 节：五个工位，逐行读")
print("=" * 68)
print("""
      cnt = 0                     ① 拿一个空桶
      for r in recs:              ② 132 个袋子，一个个过手
          if "算力" in r["text"]:  ③ 筛子：这三个字在这一块里吗？
              cnt = cnt + 1       ④ 是 → 丢进桶，桶里 +1
      print(cnt)                  ⑤ 全过完了，看桶里有几个

  三个容易混的点：

    ② 里的 r    是"当前手上这个袋子"的临时名字，每轮自动换
                所以循环体里写 r["text"]，说的是手上这一个，不是全部

    ③ 里的 in   读成"在里面"。左边是要找的字，右边是去哪找
                注意：in 的前后都是字符串，不是代码

    ④ 的缩进    四个空格。它在 if 里面，意思是"只有筛子放过才执行"
                缩进错了，这行就会对每一块都执行，数出来永远是 132
""")

cnt = 0
for r in recs:
    if "算力" in r["text"]:
        cnt = cnt + 1
print("  跑出来：含'算力'的块有", cnt, "块")
print()


print("=" * 68)
print("  第 3 节：筛子拿掉会怎样？（自己对比一下）")
print("=" * 68)

cnt = 0
for r in recs:
    cnt = cnt + 1
print("  没有筛子，全数一遍：", cnt, "块   ← 一定是全部 132")
print()
print("  这就是你上次得到 466 的原因：那次连'袋子'都不是了，")
print("  循环的是正文本身，所以数的是字数，不是块数。")


print()
print("=" * 68)
print("  第 4 节：轮到你了。3 题，全是同一个形状")
print("=" * 68)
print("""
  形状：
      cnt = 0
      for r in recs:
          if ___条件___:
              cnt = cnt + 1

  条件只有两种写法：
      找字      "关键词" in r["text"]
      比字段    r["doc_no"] == "豫政〔2021〕51号"
""")

# ── 第 1 题：数出含"人工智能"的块 ──────────────────────────────────
cnt1 = 0
for r in recs:
    if "人工智能" in r["text"]:                    # ← 把 None 换成条件
        cnt1 = cnt1 + 1

# ── 第 2 题：数出来自「豫政〔2021〕51号」的块 ──────────────────────
cnt2 = 0
for r in recs:
    if r["doc_no"]=="豫政〔2021〕51号":                    # ← 换成条件（这题用 == ）
        cnt2 = cnt2 + 1

# ── 第 3 题：数出正文超过 450 字的块 ──────────────────────────────
# 提示：字数 = len(r["text"])，比较大小用 >
cnt3 = 0
for r in recs:
    if len(r["text"])>450:                    # ← 换成条件
        cnt3 = cnt3 + 1


# ══════════════════════════════════════════════════════════════════
#  判分机，不用改
# ══════════════════════════════════════════════════════════════════

ANS = [
    ("含'人工智能'的块",   cnt1, 53, '"人工智能" in r["text"]'),
    ("来自 51号 的块",     cnt2, 66, 'r["doc_no"] == "豫政〔2021〕51号"'),
    ("正文超过 450 字",    cnt3, 73, 'len(r["text"]) > 450'),
]

print()
print("-" * 68)
right = 0
for i, (name, mine, want, expr) in enumerate(ANS, 1):
    if mine == want:
        right += 1
        print("  ✅ 第 %d 题  %-18s %d" % (i, name, mine))
    else:
        print("  ❌ 第 %d 题  %-18s 你数出 %r，应该是 %d" % (i, name, mine, want))
print("-" * 68)
print("  得分：%d / 3" % right)
print("-" * 68)

if right < 3:
    print("\n  该写成什么样（照着敲，别只抄数字）：\n")
    for i, (name, mine, want, expr) in enumerate(ANS, 1):
        if mine != want:
            print("     第 %d 题（%s）：" % (i, name))
            print("        if %s:" % expr)
    print()
else:
    print("""
  3 题全对。到这里你手上已经有了 RAG 最核心的两件事：

      取一个格子      recs[10]["doc_no"]
      按条件挑一批    if "某某" in r["text"]:

  召回就是第二句：把所有块过一遍筛子，留下命中的那几个编号。
""")
