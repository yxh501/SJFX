# -*- coding: utf-8 -*-
"""第3章 案例1：收入趋势分析（Excel/Power BI 收入看板迁移为 Python）。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

F = src("第3章 商业数据分析框架", "案例1：收入趋势分析", "案例1：收入趋势分析原始数据.xlsx")
OUT = out_dir("ch03_case1_revenue_trend")
rep = Report("第3章案例1：收入趋势分析", OUT)
raw = pd.read_excel(F, sheet_name="原始数据")
raw.columns = raw.columns.str.strip()
rep.log(f"原始数据 {raw.shape}，列：{list(raw.columns)}")
raw["订单年份"] = pd.to_numeric(raw["订单年份"], errors="coerce")
raw["订单月份"] = pd.to_numeric(raw["订单月份"], errors="coerce")
raw["销售额"] = pd.to_numeric(raw["销售额"], errors="coerce")
rep.log(f"年份范围 {raw['订单年份'].min():.0f}-{raw['订单年份'].max():.0f}，月份 {raw['订单月份'].min():.0f}-{raw['订单月份'].max():.0f}，缺失={raw.isna().sum().to_dict()}")

yearly = raw.groupby("订单年份", as_index=False)["销售额"].agg(["sum"]).reset_index().rename(columns={"sum": "年度销售额"})
yearly["同比增长率"] = yearly["年度销售额"].pct_change()
yearly["增长额"] = yearly["年度销售额"].diff()
monthly = raw.groupby(["订单年份", "订单月份"], as_index=False)["销售额"].sum()
monthly["同比增速"] = monthly.groupby("订单月份")["销售额"].pct_change()
monthly["环比"] = monthly.groupby("订单年份")["销售额"].pct_change()
province = raw.groupby("销售省份", as_index=False)["销售额"].sum().sort_values("销售额", ascending=False)
province["占比"] = province["销售额"] / province["销售额"].sum(); province["累计占比"] = province["占比"].cumsum()
rep.log("\n【1】年度收入与同比"); rep.table(yearly.round(2))
rep.log("\n【2】月度收入（近12期）"); rep.table(monthly.tail(12).round(2))
rep.log("\n【3】省份销售 Top10"); rep.table(province.head(10).round(3))

# 2020 月趋势和主要省份
p2020 = raw[raw["订单年份"] == 2020].groupby("订单月份", as_index=False)["销售额"].sum()
fig, axes = plt.subplots(2, 2, figsize=(15, 10))
axes[0, 0].plot(yearly["订单年份"].astype(str), yearly["年度销售额"], marker="o", color="#4c78a8")
axes[0, 0].set_title("年度销售额与趋势"); axes[0, 0].set_ylabel("销售额")
if len(yearly) > 1:
    for i, row in yearly.iterrows():
        if pd.notna(row["同比增长率"]):
            axes[0, 0].annotate(f"{row['同比增长率']:.1%}", (i, row["年度销售额"]), textcoords="offset points", xytext=(0, 8), ha="center")
axes[0, 1].plot(monthly[monthly["订单年份"] == 2020]["订单月份"], monthly[monthly["订单年份"] == 2020]["销售额"], marker="o", color="#f58518")
axes[0, 1].set_title("2020年逐月收入"); axes[0, 1].set_xlabel("月份")
axes[1, 0].bar(province.head(12)["销售省份"], province.head(12)["销售额"], color="#54a24b")
axes[1, 0].set_title("销售省份 Top12"); axes[1, 0].tick_params(axis="x", rotation=45)
axes[1, 1].axis("off"); axes[1, 1].text(0.05, 0.9, "年度收入看板要点\n\n" + "\n".join(f"{r['订单年份']:.0f}: {r['年度销售额']:,.0f}" for _, r in yearly.iterrows()) + f"\n\nTop3省份：\n" + "\n".join(f"{r['销售省份']}: {r['销售额']:,.0f}" for _, r in province.head(3).iterrows()), fontsize=12, va="top")
fig.tight_layout(); save_fig(fig, OUT, "revenue_trend_dashboard.png")
for name, df in {"yearly": yearly, "monthly": monthly, "province": province,
                  "pivot_year_month": raw.pivot_table(index="订单月份", columns="订单年份", values="销售额", aggfunc="sum")}.items():
    save_table(df, OUT, f"{name}.csv")
rep.log("\n项目内涵：Power BI 收入看板的折线图/切片器/同比度量，在 Python 中对应日期分组、年度对比、筛选子集和 pct_change；同比要横跨相同月份比较，不能直接把相邻月当同比。")
rep.save(); print("已输出：", OUT)
