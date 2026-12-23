# -*- coding: utf-8 -*-
"""第2章 PowerBI 案例1：分省销售分析（CSV 星型模型 -> Python 看板）。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, read_csv_auto, Report, save_fig, save_table

BASE = ("第2章 数据分析方法", "5、PowerBI基本操作", "案例1")
OUT = out_dir("ch02_powerbi_case1_region_sales")
rep = Report("第2章 PowerBI案例1：分省销售分析", OUT)

category = read_csv_auto(src(*BASE, "商品类型表.csv"))
product = read_csv_auto(src(*BASE, "商品表.csv"))
orders = read_csv_auto(src(*BASE, "订单表.csv"))
detail = read_csv_auto(src(*BASE, "订单表明细表.csv")).rename(columns={"产口ID": "ProductID", "订单ID": "OrderID"})
employee = read_csv_auto(src(*BASE, "雇员表.csv"))

rep.log("\n【1】数据概况")
for n, d in [("商品类型", category), ("商品", product), ("订单", orders), ("订单明细", detail), ("雇员", employee)]:
    rep.log(f"  {n}: {len(d)} 行 {len(d.columns)} 列")
rep.log(f"订单日期范围: {orders['OrderDate'].min()} ~ {orders['OrderDate'].max()}；明细中修正教材列名错字：产口ID -> ProductID")

# 合并事实与维度，校验维度主键唯一避免膨胀
orders["OrderDate"] = pd.to_datetime(orders["OrderDate"], errors="coerce")
facts = (detail.merge(orders, on="OrderID", how="left", validate="many_to_one")
         .merge(product, on="ProductID", how="left", validate="many_to_one")
         .merge(category, on="CategoryID", how="left", validate="many_to_one")
         .merge(employee, on="EmployeeID", how="left", validate="many_to_one"))
rep.log("星型模型关系：订单明细(事实) -> 订单 -> 产品 -> 商品类型；订单 -> 雇员（维度）；merge 后行数不变校验通过。")
rep.log("DAX 口径对应的 Python 实现：SUM=销售金额、销售额成本利润差、订单数=DISTINCTCOUNT(OrderID)、平均单笔=SUM/订单数。")

facts["利润"] = facts["销售金额"] - facts["销售成本"]
facts["利润率"] = np.where(facts["销售金额"] > 0, facts["利润"] / facts["销售金额"], np.nan)
facts["年"] = facts["OrderDate"].dt.year
facts["月份"] = facts["OrderDate"].dt.to_period("M").astype(str)

kpi = {
    "订单数（DISTINCTCOUNT）": facts["OrderID"].nunique(),
    "销售总额": facts["销售金额"].sum(),
    "销售成本": facts["销售成本"].sum(),
    "销售利润": facts["利润"].sum(),
    "平均每订单销售额": facts["销售金额"].sum() / facts["OrderID"].nunique(),
    "平均利润率": facts["利润"].sum() / facts["销售金额"].sum(),
}
rep.log("\n【2】核心KPI"); rep.table(pd.DataFrame({"指标": list(kpi), "值": list(kpi.values())}))

by_province = facts.groupby("ShipProvince", as_index=False).agg(
    订单数=("OrderID", "nunique"), 销售额=("销售金额", "sum"), 成本=("销售成本", "sum"),
    利润=("利润", "sum"), 明细行数=("ProductID", "size")).sort_values("销售额", ascending=False)
by_province["利润率"] = by_province["利润"] / by_province["销售额"]
by_province["销售额占比"] = by_province["销售额"] / by_province["销售额"].sum()
by_province["累计占比"] = by_province["销售额占比"].cumsum()
rep.log("\n【3】分省销售排名（帕累托）"); rep.table(by_province.head(10))
by_employee = facts.groupby(["EmployeeID", "FullName", "gender", "City", "store"], as_index=False).agg(
    订单数=("OrderID", "nunique"), 销售额=("销售金额", "sum"), 利润=("利润", "sum")).sort_values("销售额", ascending=False)
by_employee["利润率"] = by_employee["利润"] / by_employee["销售额"]
rep.log("\n【4】员工销售排名"); rep.table(by_employee.head(10))
by_cat = facts.groupby("CategoryName", as_index=False).agg(
    销售额=("销售金额", "sum"), 成本=("销售成本", "sum"), 利润=("利润", "sum"), 数量=("OrderID", "count")).sort_values("销售额", ascending=False)
by_cat["利润率"] = by_cat["利润"] / by_cat["销售额"]
by_product = facts.groupby(["ProductID", "ProductName", "CategoryName"], as_index=False).agg(
    销售额=("销售金额", "sum"), 利润=("利润", "sum"), 销量=("OrderID", "count")).sort_values("销售额", ascending=False)
monthly = facts.groupby("月份", as_index=False).agg(销售额=("销售金额", "sum"), 利润=("利润", "sum"))
monthly["同比增长率"] = monthly["销售额"].pct_change(12)
rep.log("\n【5】按商品类别销售"); rep.table(by_cat)
rep.log("\n【6】月度趋势（末12月同比需跨年，数据约3年）"); rep.table(monthly.tail(12))

# 保存表
for name, df in {"kpi": pd.DataFrame({"指标": list(kpi), "值": list(kpi.values())}),
                  "by_province": by_province, "by_employee": by_employee,
                  "by_category": by_cat, "by_product": by_product, "monthly": monthly,
                  "orders_enriched": facts}.items():
    save_table(df, OUT, f"{name}.csv")

# 图表：KPI/分区图、分省柱状图、月度趋势、类别饼图
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
top = by_province.head(12)
axes[0, 0].bar(top["ShipProvince"], top["销售额"], color="#4c78a8")
axes[0, 0].set_title("各省销售额 Top12"); axes[0, 0].tick_params(axis="x", rotation=45)
axes[0, 1].barh(by_employee.head(10)["FullName"], by_employee.head(10)["销售额"], color="#f58518")
axes[0, 1].invert_yaxis(); axes[0, 1].set_title("员工销售额 Top10")
axes[1, 0].plot(monthly["月份"], monthly["销售额"], marker="o", color="#54a24b")
axes[1, 0].set_title("月度销售额趋势"); axes[1, 0].tick_params(axis="x", rotation=60)
axes[1, 1].pie(by_cat["销售额"], labels=by_cat["CategoryName"], autopct="%1.1f%%", startangle=90)
axes[1, 1].set_title("商品类别销售额构成")
fig.tight_layout(); save_fig(fig, OUT, "case1_dashboard.png")

# 同比分析：按年月，只有同月跨年才有同比
monthly2 = facts.assign(ym=facts["OrderDate"].dt.to_period("M")).groupby("ym", as_index=False)["销售金额"].sum()
monthly2["去年同月"] = monthly2["销售金额"].shift(12)
monthly2["同比增速"] = monthly2["销售金额"] / monthly2["去年同月"] - 1
rep.log("\n【7】同比增速（标准口径：今年/去年同月-1）"); rep.table(monthly2.tail(12))
save_table(monthly2, OUT, "monthly_yoy.csv")
rep.log("\n项目内涵：从“一表销售看板”迁移到 Python 时保留业务口径——星型模型维度唯一、度量可复算、筛选上下文用 groupby 表达；同比率需要先对齐同月而非简单 pct_change。")
rep.save(); print("已输出：", OUT)

