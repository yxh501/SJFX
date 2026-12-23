# -*- coding: utf-8 -*-
"""第2章 分析的基础范式（Excel/Power BI→Python）。

包含六个基础分析范式：
1. 波士顿矩阵（BCG）：市场份额 × 销售增长率
2. RFM 客户价值模型
3. 用户忠诚度模型（F/M 四分位数评分）
4. 同期群（ Cohort ）留存分析
5. 漏斗转化分析
6. 相关分析与线性回归
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from cda_common import src, out_dir, read_excel_sheet, Report, save_fig, save_table

OUT = out_dir("ch02_base_paradigms")
rep = Report("第2章：分析的基础范式（Excel/Power BI→Python）", OUT)
base = ("第2章 数据分析方法", "1、分析的基础范式")
no_ans = "data-无答案"
ans = "data-有答案"

# ===========================================================================
# 1. 波士顿矩阵
# ===========================================================================
rep.log("\n【1】波士顿矩阵（BCG）")
bcg = read_excel_sheet(src(*base, no_ans, "1-1波士顿矩阵.xlsx"), "销售表")
bcg["销售日期"] = pd.to_datetime(bcg["销售日期"])
bcg["订单金额"] = pd.to_numeric(bcg["单价"], errors="coerce") * pd.to_numeric(bcg["销量"], errors="coerce")
bcg["月份"] = bcg["销售日期"].dt.month
monthly = bcg.pivot_table(index="品牌", columns="月份", values="订单金额", aggfunc="sum", fill_value=0)
total_market = bcg["订单金额"].sum()
brand_total = bcg.groupby("品牌")["订单金额"].sum()
brand_share = brand_total / total_market
if 7 in monthly.columns and 8 in monthly.columns:
    brand_growth = (monthly[8] - monthly[7]) / monthly[7].replace(0, np.nan)
    total_market_growth = (monthly[8].sum() - monthly[7].sum()) / monthly[7].sum()
else:
    brand_growth = pd.Series(0, index=monthly.index, dtype=float)
    total_market_growth = 0.0
avg_share = brand_share.mean()
bcg_table = pd.DataFrame({"销售额": brand_total, "销售额占比": brand_share, "销售增长率": brand_growth}).fillna(0)
bcg_table["占有率判断"] = np.where(bcg_table["销售额占比"] >= avg_share, "高份额", "低份额")
bcg_table["增长判断"] = np.where(bcg_table["销售增长率"] >= total_market_growth, "高增长", "低增长")
conditions = [
    (bcg_table["占有率判断"] == "高份额") & (bcg_table["增长判断"] == "高增长"),
    (bcg_table["占有率判断"] == "高份额") & (bcg_table["增长判断"] == "低增长"),
    (bcg_table["占有率判断"] == "低份额") & (bcg_table["增长判断"] == "高增长"),
]
choices = ["明星业务", "现金牛业务", "问题业务"]
bcg_table["BCG分类"] = np.select(conditions, choices, default="瘦狗业务")
rep.log(f"总市场规模：{total_market:,.2f}；品牌平均市场占有率阈值：{avg_share:.4%}；总市场环比增长率阈值：{total_market_growth:.4%}")
rep.table(bcg_table.sort_values("销售额占比", ascending=False))
rep.log("项目内涵：用份额判断竞争地位、用增长率判断市场吸引力；Python 用 groupby/pivot_table 替代 Excel 透视表与公式。")

fig, ax = plt.subplots(figsize=(8, 6))
for brand, row in bcg_table.iterrows():
    ax.scatter(row["销售额占比"], row["销售增长率"], s=70)
    ax.annotate(brand, (row["销售额占比"], row["销售增长率"]), xytext=(4, 4), textcoords="offset points")
ax.axvline(avg_share, color="gray", linestyle="--", linewidth=1)
ax.axhline(total_market_growth, color="gray", linestyle="--", linewidth=1)
ax.set_xlabel("销售额占比（市场份额代理指标）"); ax.set_ylabel("销售额环比增长率")
ax.set_title("BCG 波士顿矩阵"); save_fig(fig, OUT, "bcg_matrix.png")
save_table(bcg_table.reset_index(), OUT, "bcg_classification.csv")

# ===========================================================================
# 2. RFM 模型
# ===========================================================================
rep.log("\n【2】RFM 客户价值模型")
rfm_raw = read_excel_sheet(src(*base, ans, "1-2RFM模型-参考.xlsx"), "原始数据", usecols="A:H")
rfm_raw["销售日期"] = pd.to_datetime(rfm_raw["销售日期"], errors="coerce")
rfm_raw["销售金额"] = pd.to_numeric(rfm_raw["销售金额"], errors="coerce")
analysis_date = pd.Timestamp("2019-08-03")  # 教材参考答案 B1 中给定的分析时点
rfm = rfm_raw.groupby("用户编号").agg(
    最近一次消费日期=("销售日期", "max"),
    消费频次=("流水号", "nunique"),
    消费金额=("销售金额", "sum"),
)
rfm["R时间间隔"] = (analysis_date - rfm["最近一次消费日期"]).dt.days
R_mean, F_mean, M_mean = rfm["R时间间隔"].mean(), rfm["消费频次"].mean(), rfm["消费金额"].mean()
rfm["R程度"] = np.where(rfm["R时间间隔"] < R_mean, "高", "低")
rfm["F程度"] = np.where(rfm["消费频次"] > F_mean, "高", "低")
rfm["M程度"] = np.where(rfm["消费金额"] > M_mean, "高", "低")
seg_map = {
    ("高", "高", "高"): "重要价值用户", ("高", "低", "高"): "重要发展用户",
    ("低", "高", "高"): "重要保持用户", ("低", "低", "高"): "重要挽留用户",
    ("高", "高", "低"): "一般价值用户", ("高", "低", "低"): "一般发展用户",
    ("低", "高", "低"): "一般保持用户", ("低", "低", "低"): "一般挽留用户",
}
rfm["用户类别"] = [seg_map[(r, f, m)] for r, f, m in zip(rfm["R程度"], rfm["F程度"], rfm["M程度"])]
rfm_summary = rfm.groupby("用户类别").agg(用户数=("消费金额", "size"), 消费金额合计=("消费金额", "sum"), 平均消费金额=("消费金额", "mean"))
rfm_summary["用户数占比"] = rfm_summary["用户数"] / rfm_summary["用户数"].sum()
rfm_summary["消费额占比"] = rfm_summary["消费金额合计"] / rfm_summary["消费金额合计"].sum()
rep.log(f"分析时点：{analysis_date:%Y-%m-%d}；用户数：{len(rfm):,}；R均值={R_mean:.2f}天，F均值={F_mean:.2f}，M均值={M_mean:.2f}元")
rep.table(rfm_summary.sort_values("消费额占比", ascending=False))
rep.log("项目内涵：R 衡量最近活跃度（越小越好），F 衡量购买频次，M 衡量消费金额；按用户分群制定差异化运营策略。")

fig, ax = plt.subplots(figsize=(10, 5))
rfm_summary_sorted = rfm_summary.sort_values("消费额占比", ascending=False)
ax.barh(rfm_summary_sorted.index, rfm_summary_sorted["消费额占比"], color="#4c78a8")
ax.set_xlabel("消费额占比"); ax.set_title("RFM 八类用户消费额占比"); ax.invert_yaxis()
save_fig(fig, OUT, "rfm_segments.png")
save_table(rfm.reset_index(), OUT, "rfm_users.csv")
save_table(rfm_summary.reset_index(), OUT, "rfm_summary.csv")

# ===========================================================================
# 3. 用户忠诚度（F/M 四分位评分）
# ===========================================================================
rep.log("\n【3】用户忠诚度模型")
loyal_raw = pd.read_excel(src(*base, no_ans, "1-3用户忠诚度模型.xlsx"), sheet_name="销售流水表")
loyal_raw["消费日期"] = pd.to_datetime(loyal_raw["消费日期"], errors="coerce")
loyal_pot = pd.read_excel(src(*base, ans, "1-3用户忠诚度模型-参考.xlsx"), sheet_name="潜在&易流失用户")
analysis_date_l = pd.Timestamp("2021-01-01")
cutoff = analysis_date_l - pd.Timedelta(days=13 * 7)  # 2020-10-02
recent_orders = (loyal_raw[loyal_raw["消费日期"] > cutoff]
                 .groupby("会员编号")["订单编号"].nunique().rename("最近13周订单数"))
loyal_agg = loyal_raw.groupby("会员编号").agg(消费次数=("订单编号", "nunique"), 消费额=("消费金额", "sum"))
loyal_agg = loyal_agg.join(recent_orders).fillna({"最近13周订单数": 0})
loyal_agg["总订单数"] = loyal_agg["消费次数"]
loyal_agg["是否潜在易流失"] = np.where(loyal_agg["最近13周订单数"] == 0, "易流失用户",
                                      np.where((loyal_agg["总订单数"] == 1), "潜在用户", "其他"))
seg = loyal_agg[loyal_agg["是否潜在易流失"].isin(["潜在用户", "易流失用户"])]
rep.log(f"分析时点 {analysis_date_l:%Y-%m-%d}，最近13周起点 {cutoff:%Y-%m-%d}；会员 {len(loyal_agg)}，"
        f"潜在/易流失 {len(seg)}（易流失 {(seg['是否潜在易流失']=='易流失用户').sum()}，潜在用户 {(seg['是否潜在易流失']=='潜在用户').sum()}）")
remain = loyal_agg[loyal_agg["是否潜在易流失"] == "其他"].copy()
Q1_f, Q3_f = remain["消费次数"].quantile([0.25, 0.75])
Q1_m, Q3_m = remain["消费额"].quantile([0.25, 0.75])
def score3(series, q1, q3):
    return np.where(series < q1, 1, np.where(series > q3, 3, 2))
remain["F评分"] = score3(remain["消费次数"], Q1_f, Q3_f)
remain["M评分"] = score3(remain["消费额"], Q1_m, Q3_m)
remain["总分"] = remain["F评分"] + remain["M评分"]
remain["用户类别"] = np.select(
    [remain["总分"] == 6, remain["总分"] == 5, remain["总分"] == 4],
    ["忠诚用户", "进阶用户", "普通用户"], default="低价值用户")
rep.log(f"四分位数阈值：消费次数 Q1={Q1_f:.1f}, Q3={Q3_f:.1f}；消费额 Q1={Q1_m:.2f}, Q3={Q3_m:.2f}")
rep.log("参考文件答案使用 QUARTILE(...,1/3)，Python 的 quantile(.25/.75) 对应同一分位数口径；潜在/易流失用户不参与忠诚度评分。")
rep.table(remain["用户类别"].value_counts().rename("人数").to_frame())
save_table(loyal_agg.reset_index(), OUT, "loyalty_all_members.csv")
save_table(remain.reset_index(), OUT, "loyalty_scores.csv")
save_table(seg.reset_index(), OUT, "potential_churn_users.csv")

# ===========================================================================
# 4. 同期群分析
# ===========================================================================
rep.log("\n【4】同期群（Cohort）留存分析")
cohort_raw = pd.read_excel(src(*base, no_ans, "1-4同期群分析.xlsx"), sheet_name="用户登录明细")
cohort_raw["注册日期"] = pd.to_datetime(cohort_raw["注册日期"]).dt.normalize()
cohort_raw["登录时点"] = pd.to_datetime(cohort_raw["登录时点"])
cohort_raw["登录日期"] = cohort_raw["登录时点"].dt.normalize()
reg_daily = cohort_raw.drop_duplicates("用户编号").groupby("注册日期")["用户编号"].nunique().rename("注册用户数")
reg_daily_df = reg_daily.reset_index()
reg_daily_df["环比增长"] = reg_daily_df["注册用户数"].pct_change()
login_daily = cohort_raw.groupby("登录日期")["用户编号"].nunique().rename("登录用户数").reset_index()
cohort_raw["注册日"] = cohort_raw["注册日期"]
cohort_raw["第几天"] = (cohort_raw["登录日期"] - cohort_raw["注册日期"]).dt.days
cohort_raw = cohort_raw[(cohort_raw["第几天"] >= 0) & (cohort_raw["第几天"] <= 29)]
cohort_size = cohort_raw.drop_duplicates("用户编号").groupby("注册日")["用户编号"].nunique()
cohort_active = cohort_raw.drop_duplicates(["用户编号", "第几天"]).groupby(["注册日", "第几天"])["用户编号"].nunique().unstack(fill_value=0)
cohort_matrix = cohort_active.div(cohort_size, axis=0)
cohort_matrix.columns = [f"第{int(c)+1}日" for c in cohort_matrix.columns]
cohort_matrix.insert(0, "新增用户数", cohort_size)
rep.log(f"注册用户总数：{cohort_raw['用户编号'].nunique()}；注册日期范围：{cohort_raw['注册日期'].min():%Y-%m-%d} ~ {cohort_raw['注册日期'].max():%Y-%m-%d}")
rep.log("注册用户数（按日）：")
rep.table(reg_daily_df.head(10))
rep.log("留存矩阵示例（前5个注册同期群）：")
rep.table(cohort_matrix.head(5).round(3))

fig, ax = plt.subplots(figsize=(13, 5))
im = ax.imshow(cohort_matrix.drop(columns=["新增用户数"]).values.astype(float), aspect="auto", cmap="Blues", vmin=0, vmax=1)
ax.set_yticks(range(len(cohort_matrix))); ax.set_yticklabels([f"{d:%m-%d}" for d in cohort_matrix.index])
ax.set_xticks(range(cohort_matrix.shape[1] - 1)); ax.set_xticklabels(cohort_matrix.columns[1:], rotation=90)
ax.set_title("同期群次日/逐日活跃留存矩阵（按注册日）"); fig.colorbar(im, ax=ax, label="留存率")
fig.tight_layout(); save_fig(fig, OUT, "cohort_retention_heatmap.png")
save_table(cohort_matrix.reset_index(), OUT, "cohort_retention_matrix.csv")
save_table(reg_daily_df, OUT, "registration_daily.csv")
save_table(login_daily, OUT, "login_daily.csv")

# ===========================================================================
# 5. 漏斗分析
# ===========================================================================
rep.log("\n【5】漏斗分析")
funnel_file = src(*base, no_ans, "2-1漏斗图.xlsx")
demo = pd.read_excel(funnel_file, sheet_name="演示", header=2).iloc[:, :3]
demo = demo.dropna(subset=["阶段", "用户数"]).copy()
demo["用户数"] = pd.to_numeric(demo["用户数"], errors="coerce")
demo = demo.dropna(subset=["用户数"])
demo["环节转化率"] = demo["用户数"] / demo["用户数"].shift(1)
demo["总体转化率"] = demo["用户数"] / demo["用户数"].iloc[0]
practice = pd.read_excel(funnel_file, sheet_name="练习", header=None)
practice_rows = practice.iloc[2:6, 1:4].copy()
practice_rows.columns = ["用户行为", "用户数", "转化率"]
practice_rows["用户数"] = pd.to_numeric(practice_rows["用户数"], errors="coerce")
practice_rows["环节转化率"] = practice_rows["用户数"] / practice_rows["用户数"].shift(1)
practice_rows["总体转化率"] = practice_rows["用户数"] / practice_rows["用户数"].iloc[0]
rep.log("演示漏斗：")
rep.table(demo[["阶段", "用户数", "环节转化率", "总体转化率"]].round(4))
rep.log("练习漏斗：")
rep.table(practice_rows[["用户行为", "用户数", "环节转化率", "总体转化率"]].round(4))
rep.log("项目内涵：漏斗用于定位客户旅程中流失最大的环节；环节转化率=当前环节/上一环节，总体转化率=当前环节/首环节。")
save_table(demo.reset_index(drop=True), OUT, "funnel_demo.csv")
save_table(practice_rows.reset_index(drop=True), OUT, "funnel_practice.csv")

# ===========================================================================
# 6. 相关分析与回归
# ===========================================================================
rep.log("\n【6】相关分析与线性回归")
corr_df = pd.read_excel(src(*base, ans, "3-1相关分析-参考.xlsx"), sheet_name="原始数据")
x = pd.to_numeric(corr_df["x"], errors="coerce").dropna().to_numpy()
y = pd.to_numeric(corr_df.loc[corr_df["x"].notna(), "y"], errors="coerce").to_numpy()
r, p_value = stats.pearsonr(x, y)
slope, intercept, r_value, p_reg, std_err = stats.linregress(x, y)
rep.log(f"样本量={len(x)}，样本相关系数 r={r:.6f}，R²={r**2:.6f}，p值={p_value:.3e}")
rep.log(f"线性回归：y = {slope:.4f} × x + {intercept:.4f}（斜率标准误={std_err:.4f}）")
rep.log("项目内涵：相关分析衡量两个变量线性关系的方向与强弱；回归给出可解释的预测关系。相关不等于因果。")
fig, ax = plt.subplots(figsize=(7, 5))
ax.scatter(x, y, color="#4c78a8", label="样本")
xx = np.linspace(x.min(), x.max(), 100)
ax.plot(xx, slope * xx + intercept, color="red", label=f"拟合线 r={r:.3f}")
ax.set_xlabel("x"); ax.set_ylabel("y"); ax.set_title("相关分析散点图与回归线"); ax.legend()
save_fig(fig, OUT, "correlation_regression.png")
pd.DataFrame({"x": x, "y": y}).to_csv(OUT / "correlation_data.csv", index=False, encoding="utf-8-sig")

rep.log("\n小结：六个基础范式分别回答“业务组合如何配置、哪些客户最重要、哪些客户会流失、"
        "用户是否持续活跃、哪一步转化流失、变量之间是否存在关系”，Python 统一用 pandas 聚合与可视化复现。")
rep.save()
print("已输出：", OUT)
