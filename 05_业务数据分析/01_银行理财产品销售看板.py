# -*- coding: utf-8 -*-
"""第5章 案例1：银行理财产品销售看板（Power BI 迁移 Python）。
业务：2500万月度目标，当前29日时点，假设本月31天；分析完成率、客户群体购买倾向。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

F = src("第5章 业务数据分析", "第5章  PowerBI业务看板案例-银行案例", "银行案例数据 - 学员用.xlsx")
OUT = out_dir("ch05_bank_wealth_dashboard")
rep = Report("第5章：银行理财产品销售看板", OUT)
risk_map = pd.read_excel(F, sheet_name="风险偏好说明表")
cat_map = pd.read_excel(F, sheet_name="品类说明表")
edu_map = pd.read_excel(F, sheet_name="学历说明表")
sales = pd.read_excel(F, sheet_name="销售数据")
for d in [risk_map, cat_map, edu_map, sales]: d.columns = d.columns.str.strip()
# 合并维度名称
df = (sales.merge(risk_map, on="风险编号", how="left", validate="many_to_one")
      .merge(cat_map, on="品类编号", how="left", validate="many_to_one")
      .merge(edu_map, on="学历编号", how="left", validate="many_to_one"))
for c in ["购买金额", "期限", "收益"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
TARGET = 25_000_000
sales_total = df["购买金额"].sum()
completion = sales_total / TARGET
time_progress = 29 / 31
gap = max(TARGET - sales_total, 0)
rep.log(f"销售记录={len(df)} 行；销售总额={sales_total:,.2f}；目标={TARGET:,.0f}")
rep.log(f"目标完成率={completion:.2%}；时间进度(29/31)={time_progress:.2%}；剩余缺口={gap:,.2f}；剩余2天需日均={gap/2:,.2f}")
rep.log("\n【1】按风险偏好"); rep.table(df.groupby("风险说明").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum"), 平均金额=("购买金额", "mean")).sort_values("销售额", ascending=False))
rep.log("\n【2】按产品品类"); rep.table(df.groupby("品类名称").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum"), 平均金额=("购买金额", "mean")).sort_values("销售额", ascending=False))
rep.log("\n【3】按年龄段"); rep.table(df.groupby("年龄").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).sort_values("销售额", ascending=False))
rep.log("\n【4】按性别"); rep.table(df.groupby("性别").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).sort_values("销售额", ascending=False))
rep.log("\n【5】按家庭年收入"); rep.table(df.groupby("家庭年收入").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).sort_values("销售额", ascending=False))
rep.log("\n【6】按学历"); rep.table(df.groupby("学历名称").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).sort_values("销售额", ascending=False))
rep.log("\n【7】按购买目的"); rep.table(df.groupby("购买目的").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).sort_values("销售额", ascending=False))
rep.log("\n【8】按选择本行原因"); rep.table(df.groupby("选择本行的原因").agg(销售笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).sort_values("销售额", ascending=False))

# 客户群体购买倾向：按风险、收入、年龄交叉看主要购买目的和品类
cross = df.groupby(["风险说明", "购买目的"]).agg(笔数=("购买金额", "count"), 销售额=("购买金额", "sum")).reset_index()
rep.log("\n【9】风险偏好 × 购买目的 Top（按风险销售额占比）"); cross["销售额占比(风险内)"] = cross.groupby("风险说明")["销售额"].transform(lambda x: x / x.sum()); rep.table(cross.sort_values("销售额", ascending=False).head(10).round(3))

# 可视化看板
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
axes[0, 0].axis("off")
axes[0, 0].text(0.02, 0.95, f"银行理财销售看板（29日时点）\n\n销售总额：{sales_total:,.0f}\n月度目标：{TARGET:,.0f}\n目标完成率：{completion:.2%}\n时间进度：{time_progress:.2%}\n剩余缺口：{gap:,.0f}\n剩余2天需日均：{gap/2:,.0f}", fontsize=15, va="top", linespacing=1.8)
for ax, col, title in [(axes[0, 1], "风险说明", "按风险偏好销售额"), (axes[1, 0], "品类名称", "按产品品类销售额"), (axes[1, 1], "年龄", "按年龄段销售额")]:
    s = df.groupby(col)["购买金额"].sum().sort_values(ascending=False)
    if col == "风险说明": s = s.sort_index()
    ax.bar(s.index, s.values, color=["#4c78a8", "#f58518", "#54a24b", "#72b7b2", "#e45756"][:len(s)])
    ax.set_title(title); ax.tick_params(axis="x", rotation=35)
fig.tight_layout(); save_fig(fig, OUT, "bank_sales_dashboard.png")
for name, d in {"sales_enriched": df, "by_risk": df.groupby("风险说明").agg(销售额=("购买金额","sum"),笔数=("购买金额","count")).reset_index(),
                "by_category": df.groupby("品类名称").agg(销售额=("购买金额","sum"),笔数=("购买金额","count")).reset_index(),
                "by_age": df.groupby("年龄").agg(销售额=("购买金额","sum"),笔数=("购买金额","count")).reset_index(),
                "by_gender": df.groupby("性别").agg(销售额=("购买金额","sum"),笔数=("购买金额","count")).reset_index(),
                "by_income": df.groupby("家庭年收入").agg(销售额=("购买金额","sum"),笔数=("购买金额","count")).reset_index(),
                "risk_purpose_cross": cross}.items():
    save_table(d, OUT, f"{name}.csv")
rep.log("\n项目内涵：Power BI 的度量值（销售额、目标完成率、同比环比）和切片器（风险/品类/年龄）在 Python 中由 groupby + 汇总值 + 筛选子集实现；KPI 之外要形成客户分群和行动建议。")
rep.save(); print("已输出：", OUT)
