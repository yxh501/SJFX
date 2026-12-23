# -*- coding: utf-8 -*-
"""第2章：统计制图原理——同一份销售数据的多种图表选择。
数据：第2章 数据分析方法\3、统计制图原理\sale.csv（2010-2012 东/南/西/北 市场销售额与利润）。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import matplotlib.pyplot as plt
import pandas as pd
from cda_common import src, out_dir, read_csv_auto, Report, save_fig, save_table

OUT = out_dir("ch02_chart_principles")
rep = Report("第2章：统计制图原理——图表选择实验", OUT)
df = read_csv_auto(src("第2章 数据分析方法", "3、统计制图原理", "sale.csv"))
df.columns = [str(c).strip() for c in df.columns]
df["year"] = df["year"].astype(int)
df["market"] = df["market"].astype(str).str.strip()
df["sale"] = pd.to_numeric(df["sale"])
df["profit"] = pd.to_numeric(df["profit"])
df["profit_rate"] = df["profit"] / df["sale"]
rep.log("原始数据行数：", len(df), "；年份：", sorted(df["year"].unique().tolist()), "；市场：", sorted(df["market"].unique().tolist()))
rep.table(df)
year_pivot = df.pivot_table(index="year", columns="market", values="sale", aggfunc="sum")
market_pivot = df.pivot_table(index="market", columns="year", values="sale", aggfunc="sum")
profit_pivot = df.pivot_table(index="market", columns="year", values="profit", aggfunc="sum")
rep.log("\n销售额（年份×市场）："); rep.table(year_pivot)
rep.log("\n市场销售额汇总："); rep.table(market_pivot)
rep.log("\n市场利润率汇总："); rep.table(market_pivot.apply(lambda col: col / market_pivot[col.name]) if False else pd.DataFrame({"sale": market_pivot.sum(axis=1), "profit": profit_pivot.sum(axis=1), "profit_rate": profit_pivot.sum(axis=1) / market_pivot.sum(axis=1)}).round(4))
save_table(df, OUT, "ch02_chart_sale_data.csv")
save_table(year_pivot, OUT, "ch02_chart_sale_year_market.csv")
save_table(profit_pivot, OUT, "ch02_chart_profit_year_market.csv")

# 1) 折线图：时间趋势，比较多个市场
fig, ax = plt.subplots(figsize=(9, 5))
for m in year_pivot.columns:
    ax.plot(year_pivot.index, year_pivot[m], marker="o", label=m)
ax.set_title("各市场销售额年度趋势（折线图：看趋势）"); ax.set_xlabel("年份"); ax.set_ylabel("销售额"); ax.legend(title="市场"); ax.grid(alpha=.3)
save_fig(fig, OUT, "01_line_sales_trend.png")
# 2) 簇状柱状图：跨类别比较
fig, ax = plt.subplots(figsize=(9, 5))
year_pivot.plot(kind="bar", ax=ax); ax.set_title("各市场销售额对比（簇状柱状图：比较大小）"); ax.set_ylabel("销售额"); ax.grid(axis="y", alpha=.3)
save_fig(fig, OUT, "02_bar_market_comparison.png")
# 3) 100% 堆叠柱状图：看构成比例
share = year_pivot.div(year_pivot.sum(axis=1), axis=0) * 100
fig, ax = plt.subplots(figsize=(9, 5))
share.plot(kind="bar", stacked=True, ax=ax, width=.55); ax.set_title("各市场销售额构成（100%堆叠柱：看比例）"); ax.set_ylabel("占比 %"); ax.legend(title="市场")
save_fig(fig, OUT, "03_100pct_stacked_share.png")
# 4) 散点图：关系分析（利润率 vs 销售额）
fig, ax = plt.subplots(figsize=(8, 5))
for m, g in df.groupby("market"):
    ax.scatter(g["sale"], g["profit"], s=70, label=m)
    for _, r in g.iterrows():
        ax.annotate(str(r["year"]), (r["sale"], r["profit"]), fontsize=8, xytext=(3, 3), textcoords="offset points")
ax.set_title("销售额与利润的关系（散点图：看相关关系）"); ax.set_xlabel("销售额"); ax.set_ylabel("利润"); ax.legend(); ax.grid(alpha=.3)
save_fig(fig, OUT, "04_scatter_sale_profit.png")
# 5) 饼图：占比（类别少时可用；这里用市场合计）
fig, ax = plt.subplots(figsize=(6, 6))
tot = market_pivot.sum(axis=1)
ax.pie(tot, labels=tot.index, autopct="%1.1f%%", startangle=90); ax.set_title("四市场销售额占比（饼图：看构成）")
save_fig(fig, OUT, "05_pie_market_share.png")
# 6) 组合 dashboard：避免双轴误导，销售额与利润分开面板
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
year_pivot.plot(kind="line", marker="o", ax=axes[0], title="销售额：趋势与市场差异"); axes[0].grid(alpha=.3)
profit_pivot.plot(kind="bar", ax=axes[1], title="利润：分市场对比"); axes[1].grid(axis="y", alpha=.3)
save_fig(fig, OUT, "06_chart_selection_dashboard.png")
rep.log("\n图表选择原则：趋势用折线，大小比较用柱状，结构比例用堆叠/饼图，相关关系用散点；双轴图易造成视觉比例误读，本实验把销售额与利润放在独立面板。")
rep.save(); print("已输出：", OUT)
