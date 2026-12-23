# -*- coding: utf-8 -*-
"""第3章 案例2：财务费用分析（Excel 费用构成/环比/预算对比迁移为 Python）。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

F = src("第3章 商业数据分析框架", "案例2：财务费用分析", "案例2：财务费用分析-原始数据.xlsx")
OUT = out_dir("ch03_case2_finance_expense")
rep = Report("第3章案例2：财务费用分析", OUT)
total = pd.read_excel(F, sheet_name="总费用数据")
three = pd.read_excel(F, sheet_name="财务三大期间费用数据")
admin = pd.read_excel(F, sheet_name="管理费用数据")
for d in [total, three, admin]:
    d.columns = [str(c).strip() for c in d.columns]
admin = admin.rename(columns={"份": "月份"})
for d in [total, three, admin]:
    for c in d.columns:
        if c in ("年份", "月份", "金额"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
rep.log("总费用:"); rep.table(total)
rep.log("\n三大期间费用:"); rep.table(three)
rep.log("\n管理费用明细:"); rep.table(admin)

# 月度总费用对比与环比
total["金额环比"] = total["金额"].pct_change()
total["金额差额"] = total["金额"].diff()
# 期间费用透视：行=期间费用项，列=月份
pt = three.pivot_table(index="期间费用项", columns="月份", values="金额", aggfunc="sum")
if 6 in pt.columns and 7 in pt.columns:
    pt["差额"] = pt[7] - pt[6]; pt["增长率"] = pt[7] / pt[6] - 1
rep.log("\n【1】总费用月度对比"); rep.table(total.round(2))
rep.log("\n【2】三大期间费用环比"); rep.table(pt.reset_index().round(3))
# 管理费用明细环比
apt = admin.pivot_table(index="管理费用项", columns="月份", values="金额", aggfunc="sum")
if 6 in apt.columns and 7 in apt.columns:
    apt["差额"] = apt[7] - apt[6]; apt["增长率"] = apt[7] / apt[6] - 1
rep.log("\n【3】管理费用明细环比"); rep.table(apt.reset_index().round(3))
# 管理费用大类占三大期间费用比例
if 6 in pt.columns and "管理费用" in pt.index:
    share6 = pt.loc["管理费用", 6] / pt[6].sum()
    share7 = pt.loc["管理费用", 7] / pt[7].sum()
    rep.log(f"\n管理费用占三大期间费用比例：6月={share6:.2%}，7月={share7:.2%}")

fig, axes = plt.subplots(1, 3, figsize=(18, 5.5))
x = total["月份"].astype(str)
axes[0].bar(x, total["金额"], color="#4c78a8")
for i, v in enumerate(total["金额"]):
    axes[0].text(i, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=9)
axes[0].set_title("总费用：6月 vs 7月"); axes[0].set_ylabel("金额")
pt_plot = pt.drop(columns=[c for c in ["差额", "增长率"] if c in pt.columns]).sort_values(by=pt.columns[1], ascending=False)
pt_plot.plot(kind="bar", ax=axes[1], color=["#f58518", "#54a24b"])
axes[1].set_title("三大期间费用构成对比"); axes[1].tick_params(axis="x", rotation=0); axes[1].legend(title="月份")
apt_plot = apt.drop(columns=[c for c in ["差额", "增长率"] if c in apt.columns])
apt_plot.plot(kind="barh", ax=axes[2], color=["#e45756", "#72b7b2"])
axes[2].set_title("管理费用明细对比（横向条形图）"); axes[2].invert_yaxis(); axes[2].set_xlabel("金额")
fig.tight_layout(); save_fig(fig, OUT, "finance_expense_dashboard.png")
for name, df in {"total": total, "three_expenses_pivot": pt.reset_index(), "admin_expenses_pivot": apt.reset_index(),
                  "three_expenses": three, "admin_expenses": admin}.items():
    save_table(df, OUT, f"{name}.csv")
rep.log("\n项目内涵：Excel 的 SUMIFS/数据透视表/组合图，在 Python 中用 groupby + pivot_table 表达；分析时分层从“总额→期间费用三大项→管理费用明细→环比与结构占比”，才是完整的财务费用分析框架。")
rep.save(); print("已输出：", OUT)
