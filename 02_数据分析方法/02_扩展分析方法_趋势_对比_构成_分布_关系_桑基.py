# -*- coding: utf-8 -*-
"""第2章：由基础分析范式引申出的分析方法（Excel/Power Query→Python）。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
from scipy import stats
from cda_common import src, out_dir, Report, save_fig, save_table

OUT = out_dir("ch02_extended_methods")
rep = Report("第2章：扩展分析方法（趋势/对比/构成/分布/关系）", OUT)
base = ("第2章 数据分析方法", "2、由基础分析范式引申出的分析方法")
no_ans = base + ("data-无答案",)
ans = base + ("data-有答案",)

# 1 趋势分析
rep.log("\n【1】趋势分析")
t = pd.read_excel(src(*no_ans, "1趋势分析.xlsx"), sheet_name="趋势图", header=1)
t = t.rename(columns={t.columns[0]: "year", t.columns[1]: "orders"}).dropna(subset=["year", "orders"])
t["orders"] = pd.to_numeric(t["orders"], errors="coerce")
t["同比变化"] = t["orders"].diff()
t["同比增速"] = t["orders"].pct_change()
rep.log("订单量随时间的波动趋势如下（按年份）：")
rep.table(t.round(4))
rep.log("项目内涵：趋势分析关注同一指标随时间的变化方向、拐点与波动，不能只看单点值。")
fig, ax = plt.subplots(figsize=(9, 5))
ax.plot(t["year"], t["orders"], marker="o", color="#4c78a8", linewidth=2)
ax.set_xlabel("年份"); ax.set_ylabel("订单量（个）"); ax.set_title("订单量年度趋势"); ax.grid(alpha=.25)
for x_, y_ in zip(t["year"], t["orders"]):
    ax.annotate(f"{int(y_)}", (x_, y_), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8)
save_fig(fig, OUT, "trend_orders.png")
save_table(t, OUT, "trend_orders.csv")

# 2 对比分析
rep.log("\n【2】对比分析")
c = pd.read_excel(src(*no_ans, "2对比分析.xlsx"), sheet_name=0, header=1)
c = c.iloc[:, :2].dropna().copy(); c.columns = ["产品类型", "订单量"]
c["订单量"] = pd.to_numeric(c["订单量"], errors="coerce")
c = c.dropna(); c["排名"] = c["订单量"].rank(ascending=False, method="min").astype(int)
c = c.sort_values("订单量", ascending=False)
rep.log("不同产品订单量对比（降序）：")
rep.table(c)
rep.log("项目内涵：对比分析通过同口径对象之间的横向比较发现差异，须保证指标定义、时间范围与统计口径一致。")
fig, ax = plt.subplots(figsize=(10, 5))
ax.bar(c["产品类型"], c["订单量"], color="#4c78a8"); ax.set_ylabel("订单量（个）"); ax.set_title("不同产品订单量对比")
ax.tick_params(axis="x", rotation=45); ax.grid(axis="y", alpha=.25); fig.tight_layout()
save_fig(fig, OUT, "comparison_orders.png"); save_table(c, OUT, "comparison_orders.csv")

# 3 构成分析
rep.log("\n【3】构成分析")
comp = pd.read_excel(src(*no_ans, "3构成分析.xlsx"), sheet_name=0, header=3)
comp = comp.iloc[:, :2].dropna().copy(); comp.columns = ["产品类型", "销售量"]
comp["销售量"] = pd.to_numeric(comp["销售量"], errors="coerce"); comp = comp.dropna()
comp["构成比"] = comp["销售量"] / comp["销售量"].sum()
comp = comp.sort_values("销售量", ascending=False)
comp["累计构成比"] = comp["构成比"].cumsum(); comp["累计占比"] = comp["累计构成比"].round(4)
rep.log("按销量从大到小排序并计算构成比、累计构成比（用于 ABC / 帕累托判断）：")
rep.table(comp)
rep.log("项目内涵：构成分析看部分占总体的比例，适合识别主力品类、集中度与长尾；组合对比分析能判断结构变化。")
fig, ax = plt.subplots(figsize=(9, 5))
ax.bar(comp["产品类型"], comp["销售量"], color="#4c78a8", label="销售量")
ax2 = ax.twinx(); ax2.plot(comp["产品类型"], comp["累计构成比"], marker="o", color="orange", label="累计构成比")
ax.set_ylabel("销售量"); ax2.set_ylabel("累计构成比"); ax2.set_ylim(0, 1.05); ax.set_title("产品销量构成（帕累托）")
ax.tick_params(axis="x", rotation=45); fig.tight_layout(); save_fig(fig, OUT, "composition_pareto.png")
save_table(comp, OUT, "composition_sales.csv")

# 4 分布分析
rep.log("\n【4】分布分析")
wb_dist = pd.ExcelFile(src(*no_ans, "4分布分析.xlsx"))
raw = wb_dist.parse("分布分析", header=None)
traffic = pd.to_numeric(raw.iloc[2:58, 2], errors="coerce").dropna()
age = pd.to_numeric(raw.iloc[2:340, 11], errors="coerce").dropna()
avg_price = pd.to_numeric(raw.iloc[2:340, 20], errors="coerce").dropna()
def describe_s(s, name):
    q1, q3 = s.quantile(.25), s.quantile(.75)
    return pd.Series({"指标": name, "N": len(s), "均值": s.mean(), "标准差": s.std(), "最小值": s.min(),
                      "Q1": q1, "中位数": s.median(), "Q3": q3, "最大值": s.max(),
                      "IQR": q3-q1, "上限(Q3+1.5IQR)": q3+1.5*(q3-q1), "偏度": s.skew()})
dist_stats = pd.concat([describe_s(traffic, "门店客流量"), describe_s(age, "用户年龄"),
                        describe_s(avg_price, "客单价")], axis=1)
rep.log("三类数值变量的分布统计（均值/中位数/四分位数/IQR/偏度）：")
rep.table(dist_stats.round(2))
rep.log("项目内涵：分布分析用于观察数据的集中趋势、离散程度、偏态与异常值，而不是只报告平均值。")
fig, axes = plt.subplots(1, 3, figsize=(15, 4))
for ax, s, title, color in zip(axes, [traffic, age, avg_price], ["门店客流量", "用户年龄", "客单价"], ["#4c78a8", "#f58518", "#54a24b"]):
    ax.hist(s, bins=18, color=color, alpha=.8, edgecolor="white")
    ax.axvline(s.mean(), color="red", linestyle="--", label=f"均值 {s.mean():.1f}")
    ax.axvline(s.median(), color="black", linestyle=":", label=f"中位数 {s.median():.1f}")
    ax.set_title(title); ax.legend(fontsize=8); ax.grid(alpha=.2)
fig.tight_layout(); save_fig(fig, OUT, "distribution_histograms.png")
save_table(dist_stats.reset_index(names="统计量"), OUT, "distribution_stats.csv")

# 5 关系分析
rep.log("\n【5】关系分析（分类变量对比、连续变量关系）")
wb_rel = pd.ExcelFile(src(*no_ans, "5关系分析.xlsx"))
raw_rel = wb_rel.parse("关系图", header=None)
campaign = raw_rel.iloc[3:8, [1,2,3]].copy(); campaign.columns = ["营销活动", "下单用户", "未下单用户"]
campaign["下单用户"] = pd.to_numeric(campaign["下单用户"], errors="coerce"); campaign["未下单用户"] = pd.to_numeric(campaign["未下单用户"], errors="coerce")
campaign = campaign.dropna(); campaign["总人数"] = campaign["下单用户"]+campaign["未下单用户"]
campaign["下单率"] = campaign["下单用户"]/campaign["总人数"]
sales = raw_rel.iloc[1:98, [11,12,13,14]].copy(); sales.columns = ["用户id", "营销活动1", "营销活动2", "营销活动3"]
for col in sales.columns[1:]: sales[col] = pd.to_numeric(sales[col], errors="coerce")
sales = sales.dropna()
cost = raw_rel.iloc[1:59, [24,25]].copy(); cost.columns = ["产出收益", "投入成本"]
cost["产出收益"] = pd.to_numeric(cost["产出收益"], errors="coerce"); cost["投入成本"] = pd.to_numeric(cost["投入成本"], errors="coerce"); cost=cost.dropna()
r_cost, p_cost = stats.pearsonr(cost["投入成本"], cost["产出收益"])
rep.log("营销活动下单/未下单人数及下单率：")
rep.table(campaign.round(4))
rep.log(f"营销活动1/2/3的销售额描述统计：\n"+sales.iloc[:,1:].describe().round(1).to_string())
rep.log(f"投入成本与产出收益的 Pearson 相关系数 r={r_cost:.4f}, p={p_cost:.3e}。")
rep.log("项目内涵：分类变量关系看分组比例差异（可用卡方检验），连续变量关系看相关性与散点形态，注意相关不等于因果。")
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
width=.35; x=np.arange(len(campaign))
axes[0].bar(x-width/2, campaign["下单用户"], width, label="下单用户", color="#4c78a8")
axes[0].bar(x+width/2, campaign["未下单用户"], width, label="未下单用户", color="#e45756")
axes[0].set_xticks(x); axes[0].set_xticklabels(campaign["营销活动"]); axes[0].set_title("各营销活动下单情况"); axes[0].legend()
sales_long = sales.melt(id_vars="用户id", var_name="营销活动", value_name="销售额")
axes[1].boxplot([g["销售额"].values for _, g in sales_long.groupby("营销活动")], tick_labels=sorted(sales_long["营销活动"].unique()))
axes[1].set_title("各营销活动销售额分布"); axes[1].grid(alpha=.2)
fig.tight_layout(); save_fig(fig, OUT, "relationship_campaigns.png")
fig, ax = plt.subplots(figsize=(7,5))
ax.scatter(cost["投入成本"], cost["产出收益"], alpha=.75)
slope, intercept, r, p, se = stats.linregress(cost["投入成本"], cost["产出收益"])
xx=np.linspace(cost["投入成本"].min(), cost["投入成本"].max(), 100); ax.plot(xx, slope*xx+intercept, color="red", label=f"回归线 r={r:.3f}")
ax.set_xlabel("投入成本"); ax.set_ylabel("产出收益"); ax.set_title("投入成本与产出收益关系"); ax.legend()
save_fig(fig, OUT, "relationship_cost_benefit.png")
save_table(campaign, OUT, "relationship_campaign_orders.csv"); save_table(cost, OUT, "relationship_cost_benefit.csv")

# 6 桑基图（纯 matplotlib 绘制）
rep.log("\n【6】桑基图：来源→目标流量")
sank = pd.read_excel(src(*no_ans, "6桑吉图.xlsx"), sheet_name="Sheet1")
sank = sank.dropna(subset=["来源", "目标", "流量"]).copy(); sank["流量"] = pd.to_numeric(sank["流量"], errors="coerce"); sank = sank.dropna(subset=["流量"])
# 节点按层级排列
nodes = list(dict.fromkeys(list(sank["来源"]) + list(sank["目标"])))
levels = {}
for n in nodes:
    if n in sank["来源"].values:
        levels.setdefault(n, 0)
for n in nodes:
    if n not in levels: levels[n] = 1
# 目标也可能作为来源（多级）：按拓扑分层
for _ in range(len(nodes)):
    for _, row in sank.iterrows():
        if row["来源"] in levels:
            levels[row["目标"]] = max(levels.get(row["目标"], 0), levels[row["来源"]] + 1)
# 目标节点有多个级别时绘制
max_level = max(levels.values())
levels_dict = {}
for lv in range(max_level + 1):
    arr = [n for n in nodes if levels.get(n) == lv]
    levels_dict[lv] = arr
node_height = {}
for n in nodes:
    outsum = sank.loc[sank["来源"] == n, "流量"].sum(); insum = sank.loc[sank["目标"] == n, "流量"].sum()
    node_height[n] = max(outsum, insum, 1)
total_flow = sank["流量"].sum()
fig, ax = plt.subplots(figsize=(14, 8))
node_pos = {}; offsets = {n: 0 for n in nodes}
for lv, arr in levels_dict.items():
    y_top = 1.0; x = lv / max(1, max_level)
    for n in arr:
        h = node_height[n] / total_flow
        node_pos[n] = (x, y_top - h, h); y_top -= h + .03
for _, row in sank.iterrows():
    a, b, f = row["来源"], row["目标"], row["流量"]
    xa, ya, ha = node_pos[a]; xb, yb, hb = node_pos[b]
    w = f / total_flow
    # 简单带状路径
    verts = [(xa+0.01, ya+offsets[a]+w/2), (xa+0.3, ya+offsets[a]+w/2), (xb-0.3, yb+offsets[b]+w/2), (xb-0.01, yb+offsets[b]+w/2),
             (xb-0.01, yb+offsets[b]-w/2), (xb-0.3, yb+offsets[b]-w/2), (xa+0.3, ya+offsets[a]-w/2), (xa+0.01, ya+offsets[a]-w/2), (xa+0.01, ya+offsets[a]+w/2)]
    codes = [MPath.MOVETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.LINETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), facecolor="#4c78a8", alpha=.35, edgecolor="none"))
    offsets[a] += w; offsets[b] += w
for n, (x, y, h) in node_pos.items():
    ax.add_patch(plt.Rectangle((x-.012, y), .024, h, color="#1f4e79"))
    ax.text(x + (.02 if x < .5 else -.02), y+h/2, f"{n}\n({node_height[n]:.0f})", va="center", ha="left" if x < .5 else "right", fontsize=8)
ax.set_xlim(-.05, 1.05); ax.set_ylim(0, 1.05); ax.axis("off"); ax.set_title("网站用户路径流桑基图")
save_fig(fig, OUT, "sankey_user_path.png"); save_table(sank, OUT, "sankey_flows.csv")
rep.log("项目内涵：桑基图用于展示流量/金额在路径、渠道、阶段之间的流转和去向，带宽代表流量大小。")
rep.log("\n小结：趋势看时间变化，对比看对象差异，构成看部分占比，分布看数据形态，关系看变量关联，桑基看流量去向；Python 的 pandas/matplotlib 可复现这些 Excel/Power BI 分析。")
rep.save()
print("已输出：", OUT)
