# -*- coding: utf-8 -*-
"""第3章 案例3：电商平台精准营销（Excel 客户画像与细分）。
业务问题：购买客户性别/年龄分布；女性50岁以上品类与支付方式；据此提出营销建议。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

F = src("第3章 商业数据分析框架", "案例3：电商平台的精准营销", "案例3：电商平台的精准营销-原始数据.xlsx")
OUT = out_dir("ch03_case3_ecommerce_marketing")
rep = Report("第3章案例3：电商平台精准营销", OUT)
df = pd.read_excel(F, sheet_name="原始数据")
df.columns = df.columns.str.strip()
for c in ["年龄", "数量", "订单月份", "订单年份"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["性别"] = df["性别"].astype(str).str.strip()
df["品类"] = df["品类"].astype(str).str.strip()
df["支付方式"] = df["支付方式"].astype(str).str.strip()
# 与完整案例一致的分箱：18-25 / 26-35 / 36-49 / 50岁以上
def age_band(x):
    if pd.isna(x): return "未知"
    if x <= 25: return "18-25岁"
    if x <= 35: return "26-35岁"
    if x <= 49: return "36-49岁"
    return "50岁以上"
df["客户年龄段（计算）"] = df["年龄"].apply(age_band)
rep.log(f"原始数据 {df.shape}；唯一客户数={df['客户ID'].nunique()}；年份={sorted(df['订单年份'].dropna().unique().astype(int).tolist())}")
rep.log("缺失值：" + str(df.isna().sum().to_dict()))

gender = df.groupby("性别").agg(购买客户数=("客户ID", "nunique"), 订单数=("客户ID", "size"), 购买数量=("数量", "sum")).reset_index()
gender["客户占比"] = gender["购买客户数"] / gender["购买客户数"].sum()
age = df.groupby("客户年龄段（计算）").agg(购买客户数=("客户ID", "nunique"), 购买数量=("数量", "sum")).reindex(["18-25岁", "26-35岁", "36-49岁", "50岁以上"]).reset_index()
age["客户占比"] = age["购买客户数"] / age["购买客户数"].sum()
gender_age = df.groupby(["性别", "客户年龄段（计算）"]).agg(购买客户数=("客户ID", "nunique"), 购买数量=("数量", "sum")).reset_index()
cat = df.groupby("品类").agg(购买客户数=("客户ID", "nunique"), 购买数量=("数量", "sum")).sort_values("购买客户数", ascending=False).reset_index()
pay = df.groupby("支付方式").agg(购买客户数=("客户ID", "nunique"), 购买数量=("数量", "sum")).sort_values("购买客户数", ascending=False).reset_index()
rep.log("\n【1】购买客户性别分布"); rep.table(gender.round(3))
rep.log("\n【2】购买客户年龄段分布"); rep.table(age.round(3))
rep.log("\n【3】性别 × 年龄段"); rep.table(gender_age)
rep.log("\n【4】全量客户品类偏好"); rep.table(cat)
rep.log("\n【5】全量客户支付方式"); rep.table(pay)

# 目标群体：女性且50岁以上
f50 = df[(df["性别"] == "Female") & (df["客户年龄段（计算）"] == "50岁以上")].copy()
f50_cat = f50.groupby("品类").agg(购买客户数=("客户ID", "nunique"), 购买数量=("数量", "sum")).sort_values("购买客户数", ascending=False).reset_index()
f50_pay = f50.groupby("支付方式").agg(购买客户数=("客户ID", "nunique"), 购买数量=("数量", "sum")).sort_values("购买客户数", ascending=False).reset_index()
rep.log(f"\n【6】精准营销目标人群：女性50岁以上，客户数={len(f50)}")
rep.log("  品类偏好："); rep.table(f50_cat)
rep.log("  支付方式偏好："); rep.table(f50_pay)
# 生成营销规则（可按业务调整）
top_cat = f50_cat.head(3)["品类"].tolist()
top_pay = f50_pay.head(2)["支付方式"].tolist()
rep.log("\n【7】营销策略建议")
rep.log("  - 目标人群：女性、50岁以上；")
rep.log(f"  - 主推品类：{'、'.join(top_cat)}（覆盖该群体最主要的购买偏好）；")
rep.log(f"  - 支付引导：优先展示 {'、'.join(top_pay)} 的优惠/权益（按实际支付偏好）；")
rep.log("  - 文案与渠道：强调品质、舒适、便利与服务保障，避免只做年轻化/潮流化表达；")
rep.log("  - 投放前用性别×年龄×品类×支付方式交叉表细分，再做小流量 A/B 测试验证转化。")

fig, axes = plt.subplots(2, 2, figsize=(15, 10))
axes[0, 0].bar(gender["性别"], gender["购买客户数"], color=["#e45756", "#4c78a8"])
for i, r in gender.iterrows(): axes[0, 0].text(i, r["购买客户数"], f"{r['购买客户数']}\n({r['客户占比']:.1%})", ha="center", va="bottom")
axes[0, 0].set_title("购买客户性别分布"); axes[0, 0].set_ylabel("客户数")
axes[0, 1].bar(age["客户年龄段（计算）"], age["购买客户数"], color="#54a24b")
for i, r in age.iterrows(): axes[0, 1].text(i, r["购买客户数"], f"{r['购买客户数']}\n({r['客户占比']:.1%})", ha="center", va="bottom")
axes[0, 1].set_title("购买客户年龄段分布")
axes[1, 0].barh(f50_cat["品类"], f50_cat["购买客户数"], color="#f58518")
axes[1, 0].invert_yaxis(); axes[1, 0].set_title("女性50岁以上：品类偏好")
axes[1, 1].bar(f50_pay["支付方式"], f50_pay["购买客户数"], color="#72b7b2")
for i, r in f50_pay.iterrows(): axes[1, 1].text(i, r["购买客户数"], f"{r['购买客户数']}", ha="center", va="bottom")
axes[1, 1].set_title("女性50岁以上：支付方式")
fig.tight_layout(); save_fig(fig, OUT, "ecommerce_marketing_profile.png")
for name, d in {"raw_with_age": df, "gender": gender, "age": age, "gender_age": gender_age,
                "category": cat, "payment": pay, "female50_category": f50_cat, "female50_payment": f50_pay}.items():
    save_table(d, OUT, f"{name}.csv")
rep.log("\n项目内涵：Excel 的筛选/分类汇总/透视表对应 pandas 的布尔筛选、groupby、pivot_table；精准营销是从画像分布出发形成可执行的分群规则，并用转化数据闭环验证，而不是只停留在画图。")
rep.save(); print("已输出：", OUT)
