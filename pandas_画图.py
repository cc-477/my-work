# -*- coding: utf-8 -*-
# 把 20 条真实招聘数据画成两张图
# 运行：.venv\Scripts\python.exe pandas_画图.py

import pandas as pd
import matplotlib
import matplotlib.pyplot as plt

# ---- 让图里能显示中文（不设这个，中文会变成方框）----
matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "sans-serif"]
matplotlib.rcParams["axes.unicode_minus"] = False

df = pd.read_csv("data/jd_real_clean.csv")
df = df[df["应届可投"] == "是"]

# ---- 算每个类别的条数和平均薪资 ----
统计 = df.groupby("岗位类别")["薪资下限(K)"].agg(["count", "mean"])
统计 = 统计.sort_values("mean")

# 横轴的标签里带上样本量，读者一眼看到 n=2 就知道不能信
标签 = [f"{名} (n={int(行['count'])})" for 名, 行 in 统计.iterrows()]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6))

# ---- 左图：平均薪资 ----
条 = ax1.barh(标签, 统计["mean"], color="#2F5597", height=0.6)
ax1.set_xlabel("平均薪资下限（千元/月）")
ax1.set_title("各类别平均薪资下限", fontsize=12, fontweight="bold")
ax1.set_xlim(0, 18)
for b, v in zip(条, 统计["mean"]):
    ax1.text(v + 0.3, b.get_y() + b.get_height() / 2, f"{v:.1f}", va="center", fontsize=10)
ax1.grid(axis="x", alpha=0.3, linestyle="--")
ax1.set_axisbelow(True)

# ---- 右图：样本量 ----
条2 = ax2.barh(标签, 统计["count"], color="#C00000", height=0.6)
ax2.set_xlabel("岗位条数")
ax2.set_title("各类别样本量（都不足 20 条）", fontsize=12, fontweight="bold")
ax2.set_xlim(0, 8)
for b, v in zip(条2, 统计["count"]):
    ax2.text(v + 0.1, b.get_y() + b.get_height() / 2, f"{int(v)}", va="center", fontsize=10)
ax2.grid(axis="x", alpha=0.3, linestyle="--")
ax2.set_axisbelow(True)

fig.suptitle("郑州应届可投 AI / 数据类岗位薪资（13 条样本，2026-11 采集）", fontsize=13, fontweight="bold")
fig.text(0.5, 0.005, "样本量不足 20 条的类别，均值不具代表性，仅作描述", ha="center", fontsize=9, color="#666666")

plt.tight_layout(rect=[0, 0.03, 1, 0.94])
plt.savefig("figs/jd_薪资与样本量.png", dpi=150)
print("已保存 figs/jd_薪资与样本量.png")
