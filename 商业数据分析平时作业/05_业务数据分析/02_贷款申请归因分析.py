# -*- coding: utf-8 -*-
"""第5章 案例2：贷款申请归因分析（WPS/Power BI 看板迁移 Python）。
分析2021年5月申请量较4月下降的总变化及渠道贡献度，并输出月度渠道结构。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

F = src("第5章 业务数据分析", "第5章 WPS归因分析案例-银行案例", "归因分析数据.xlsx")
OUT = out_dir("ch05_bank_loan_attribution")
rep = Report("第5章：贷款申请归因分析", OUT)
df = pd.read_excel(F, sheet_name="贷款申请表")
df.columns = df.columns.str.strip()
df["申请日期"] = pd.to_datetime(df["申请日期"], errors="coerce")
df["月份"] = df["申请日期"].dt.to_period("M").astype(str)
rep.log(f"记录数={len(df)}，期间={df['申请日期'].min():%Y-%m-%d}~{df['申请日期'].max():%Y-%m-%d}，渠道={sorted(df['申请渠道'].dropna().unique())}")

month_total = df.groupby("月份").size().reset_index(name="申请量")
month_total["环比变化"] = month_total["申请量"].diff()
month_total["环比增速"] = month_total["申请量"].pct_change()
pivot = df.pivot_table(index="月份", columns="申请渠道", values="申请书编号（主键）", aggfunc="count", fill_value=0)
share = pivot.div(pivot.sum(axis=1), axis=0)
rep.log("\n【1】月度申请量趋势"); rep.table(month_total)
rep.log("\n【2】各月渠道申请量"); rep.table(pivot)
rep.log("\n【3】各月渠道占比"); rep.table(share.round(4))

# 2021年5月 vs 4月：总变化及渠道贡献度
cur, prev = "2021-05", "2021-04"
cur_v = pivot.loc[cur]; prev_v = pivot.loc[prev]
total_change = cur_v.sum() - prev_v.sum()
contrib = pd.DataFrame({"上月": prev_v, "本月": cur_v, "变化": cur_v - prev_v})
contrib["渠道贡献度"] = contrib["变化"] / total_change
contrib["渠道变化率"] = contrib["变化"] / contrib["上月"]
contrib["上月占比"] = prev_v / prev_v.sum(); contrib["本月占比"] = cur_v / cur_v.sum()
contrib["销售额权重×变化率"] = contrib["上月占比"] * contrib["渠道变化率"]
rep.log(f"\n【4】{cur} 较 {prev} 总变化={total_change}（{total_change/prev_v.sum():.2%}）")
rep.log("渠道贡献度 = 某渠道变化量 / 总变化量；所有渠道贡献度之和为100%（总变化为负时，负变化渠道为正贡献，正变化渠道为负贡献）")
rep.table(contrib.sort_values("渠道贡献度", ascending=False).round(4))
rep.log("口径说明：贡献度之和=%.2f%%；避免将“渠道变化率”直接当“贡献度”，需乘以基期占比或直接用变化量/总变化量。" % (contrib["渠道贡献度"].sum() * 100))

# 逐月环比贡献
rows = []
for i in range(1, len(pivot)):
    p, c = pivot.index[i-1], pivot.index[i]
    delta = pivot.loc[c] - pivot.loc[p]; tot = delta.sum()
    for ch in pivot.columns:
        rows.append({"月份": c, "对比月": p, "渠道": ch, "上月": pivot.loc[p, ch], "本月": pivot.loc[c, ch],
                     "变化量": delta[ch], "总变化量": tot, "渠道贡献度": delta[ch] / tot if tot else np.nan})
contrib_all = pd.DataFrame(rows)
save_table(contrib_all, OUT, "monthly_channel_attribution.csv")

fig, axes = plt.subplots(1, 2, figsize=(15, 6))
axes[0].bar(month_total["月份"], month_total["申请量"], color="#4c78a8")
axes[0].set_title("贷款申请量月度趋势"); axes[0].tick_params(axis="x", rotation=45); axes[0].set_ylabel("申请量")
contrib_sorted = contrib.sort_values("渠道贡献度")
colors = ["#e45756" if x < 0 else "#54a24b" for x in contrib_sorted["渠道贡献度"]]
axes[1].barh(contrib_sorted.index, contrib_sorted["渠道贡献度"], color=colors)
axes[1].set_title("2021年5月较4月渠道贡献度"); axes[1].set_xlabel("贡献度")
for i, v in enumerate(contrib_sorted["渠道贡献度"]):
    axes[1].text(v, i, f" {v:.1%}", va="center", ha="left" if v >= 0 else "right")
axes[1].invert_yaxis()
fig.tight_layout(); save_fig(fig, OUT, "loan_attribution_dashboard.png")
for name, d in {"monthly_total": month_total, "monthly_by_channel": pivot.reset_index(),
                "channel_share": share.reset_index(), "channel_contribution_202105": contrib.reset_index()}.items():
    save_table(d, OUT, f"{name}.csv")
rep.log("\n项目内涵：归因分析先拆总量变化为各渠道变化，再算贡献度与渠道变化率，区分“贡献大”与“增速快”；可进一步做 AB 测试验证渠道策略。")
rep.save(); print("已输出：", OUT)
