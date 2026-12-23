# -*- coding: utf-8 -*-
"""第1章 数据分析思维：商场销售数据表的星型/维度模型实现。

Excel/Power BI 教材中，这是一个多表关联的维度模型示例：产品信息表、
品牌、类别、商铺城市、日期表是维度表，产品销售数据表是事实表。
Python 实现用 pandas 模拟模型中的“一筛选多”查找与度量汇总。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

OUT = out_dir("ch01_dimension_model")
rep = Report("第1章：商场销售——维度模型（Excel/Power BI→Python）", OUT)

fp = src("第1章 数据分析思维", "维度模型演示", "商场销售数据表.xlsx")
fact = pd.read_excel(fp, sheet_name="产品销售数据表")
fact.columns = fact.columns.str.strip()
fact["销售数量"] = pd.to_numeric(fact["销售数量"], errors="coerce")
fact["销售单价"] = pd.to_numeric(fact["销售单价"], errors="coerce")
# Excel 的销售额列是 =G*H 公式；Python 中直接重算，避免依赖公式缓存
fact["销售额"] = fact["销售数量"] * fact["销售单价"]
fact["产品编号"] = fact["产品编号"].astype(str).str.upper()
fact["订单日期"] = pd.to_datetime(fact["订单日期"])

dim_product = pd.read_excel(fp, sheet_name="产品信息表")
dim_product["产品编号"] = dim_product["产品编号"].astype(str).str.upper()
dim_city = pd.read_excel(fp, sheet_name="商铺城市")
dim_date = pd.read_excel(fp, sheet_name="日期表")
dim_brand = pd.read_excel(fp, sheet_name="品牌")
dim_category = pd.read_excel(fp, sheet_name="类别")

rep.log(f"事实表：{len(fact):,} 行；维度表：产品{len(dim_product)}、城市{len(dim_city)}、日期{len(dim_date)}、品牌{len(dim_brand)}、类别{len(dim_category)}")
rep.log("主键/维度键规范化：事实表产品编号含小写 a001 等写法，统一转大写后与产品维度匹配。")

# 维度模型中的“一筛选多”：以产品信息维度补充采购单价，并检查完整性
merged = fact.merge(dim_product[["产品编号", "产品名称", "采购单价"]], on="产品编号", how="left", suffixes=("", "_维度"))
rep.log(f"产品维度未匹配行数：{merged['采购单价'].isna().sum()}")
merged["采购成本"] = merged["销售数量"] * pd.to_numeric(merged["采购单价"], errors="coerce")
merged["毛利"] = merged["销售额"] - merged["采购成本"]

kpi = {
    "记录数": len(merged),
    "销售总额": round(merged["销售额"].sum(), 2),
    "销售数量": int(merged["销售数量"].sum()),
    "平均每笔销售额": round(merged["销售额"].mean(), 2),
    "覆盖日期": f"{merged['订单日期'].min():%Y-%m-%d} ~ {merged['订单日期'].max():%Y-%m-%d}",
    "毛利总额": round(merged["毛利"].sum(), 2),
    "毛利率": round(merged["毛利"].sum() / merged["销售额"].sum(), 4),
}
rep.log("\n核心度量（类似 Power BI 的 SUM/AVERAGE/DISTINCTCOUNT）：")
rep.table(pd.DataFrame([kpi]).T.reset_index().rename(columns={0: "值"}))

by_city = merged.groupby("商铺城市", as_index=False).agg(销售额=("销售额", "sum"), 销售数量=("销售数量", "sum"), 订单行数=("销售额", "size")).sort_values("销售额", ascending=False)
by_category = merged.groupby("产品类别", as_index=False).agg(销售额=("销售额", "sum"), 销售数量=("销售数量", "sum"), 毛利=("毛利", "sum")).sort_values("销售额", ascending=False)
by_brand = merged.groupby("品牌名称", as_index=False).agg(销售额=("销售额", "sum"), 毛利=("毛利", "sum")).sort_values("销售额", ascending=False)
monthly = merged.assign(年月=merged["订单日期"].dt.to_period("M").astype(str)).groupby("年月", as_index=False)["销售额"].sum()

rep.log("\n各城市销售排名：")
rep.table(by_city)
rep.log("\n产品类别销售：")
rep.table(by_category)
rep.log("\n品牌销售 Top：")
rep.table(by_brand.head(10))

save_table(merged, OUT, "fact_sales_enriched.csv")
save_table(by_city, OUT, "city_sales.csv")
save_table(by_category, OUT, "category_sales.csv")
save_table(by_brand, OUT, "brand_sales.csv")
save_table(monthly, OUT, "monthly_sales.csv")
pd.DataFrame(kpi, index=[0]).to_csv(OUT / "kpi.csv", index=False, encoding="utf-8-sig")

fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
axes[0].barh(by_city["商铺城市"], by_city["销售额"] / 10000, color="#4c78a8")
axes[0].set_title("各城市销售额（万元）"); axes[0].invert_yaxis()
axes[1].bar(by_category["产品类别"], by_category["销售额"] / 10000, color="#f58518")
axes[1].set_title("产品类别销售额（万元）")
fig.tight_layout(); save_fig(fig, OUT, "dimension_model_kpi.png")

fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(monthly["年月"], monthly["销售额"] / 10000, marker="o", color="#54a24b")
ax.set_title("商场销售月度趋势（万元）"); ax.tick_params(axis="x", rotation=60)
fig.tight_layout(); save_fig(fig, OUT, "monthly_sales.png")

rep.log("\n项目内涵：维度表通过主键/业务键与事实表建立一对多关系，报表按城市、类别、品牌、日期切片，"
        "度量由事实表汇总得到；Python 的 merge/groupby 对应 Power BI 的关系筛选与度量计算。")
rep.save()
print("已输出：", OUT)
