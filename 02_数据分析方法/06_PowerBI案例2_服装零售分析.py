# -*- coding: utf-8 -*-
"""第2章 PowerBI 案例2：服装零售代理商销售分析。
将12张表的星型/雪花模型用 pandas merge 建模，计算销售额、折扣、连带率、
毛利、目标达成、会员占比与店铺/商品结构。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

F = src("第2章 数据分析方法", "5、PowerBI基本操作", "案例2", "服装零售-原始数据.xlsx")
OUT = out_dir("ch02_powerbi_case2_retail")
rep = Report("第2章 PowerBI案例2：服装零售代理商销售分析", OUT)

sheets = {}
for name in ["零售单", "零售单明细", "属性表", "颜色表", "尺码表", "员工表", "SKU表",
             "款号表", "店铺表", "vip表", "员工月目标表", "店铺月目标表"]:
    sheets[name] = pd.read_excel(F, sheet_name=name)
    rep.log(f"  {name}: {sheets[name].shape}")

orders = sheets["零售单"].copy()
lines = sheets["零售单明细"].copy()
vip = sheets["vip表"].copy()
stores = sheets["店铺表"].copy()
employees = sheets["员工表"].copy()
sku = sheets["SKU表"].copy()
style = sheets["款号表"].copy()
colors = sheets["颜色表"].copy()
sizes = sheets["尺码表"].copy()
attr = sheets["属性表"].copy()
sm_target = sheets["店铺月目标表"].copy()
em_target = sheets["员工月目标表"].copy()

# 类型统一，避免 merge 时 int/float 不匹配
for df, cols in [(orders, ["订单id", "店铺id", "会员id", "员工id", "订单日期id"]),
                 (lines, ["订单明细id", "订单id", "商品id"]),
                 (vip, ["VIPid"]), (stores, ["店铺id", "品牌id"]), (employees, ["员工id", "店铺id"]),
                 (sku, ["SKUid", "款号id", "颜色id", "尺码id"]), (style, ["款号id", "品牌id", "年份id", "季节id", "大类id"])]:
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

orders["订单日期"] = pd.to_datetime(orders["订单日期"], errors="coerce")
orders["年月"] = orders["订单日期"].dt.strftime("%Y%m").astype("float")
# 事实表明细 + 维度：明细(事实) left join 订单，订单 join 店铺/员工；商品 -> SKU -> 款号
fact = (lines.merge(orders, on="订单id", how="left", suffixes=("", "_头"), validate="many_to_one")
        .merge(sku, left_on="商品id", right_on="SKUid", how="left")
        .merge(style, on="款号id", how="left", suffixes=("", "_款"))
        .merge(colors, on="颜色id", how="left")
        .merge(sizes, on="尺码id", how="left"))
# 成本 = 款号成本 * 明细数量
fact["成本金额"] = pd.to_numeric(fact["成本"], errors="coerce") * pd.to_numeric(fact["数量"], errors="coerce")

# 订单级事实表，供店铺/员工/会员/月度指标使用（不重复累加明细）
order_fact = (orders.merge(stores, on="店铺id", how="left", validate="many_to_one")
              .merge(employees, on="员工id", how="left", validate="many_to_one", suffixes=("", "_员工"))
              .merge(vip, left_on="会员id", right_on="VIPid", how="left", validate="many_to_one"))
order_fact["是否会员"] = np.where(order_fact["会员id"].notna(), "会员", "非会员")
# 年龄（按2021-01-01口径，教材数据截止约2020年）
for dcol in ["出生日期"]:
    if dcol in order_fact.columns:
        birth = pd.to_datetime(order_fact[dcol].astype(str), format="%Y%m%d", errors="coerce")
        order_fact["会员年龄"] = ((pd.Timestamp("2021-01-01") - birth).dt.days / 365.25).round(0)
        order_fact["年龄段"] = pd.cut(order_fact["会员年龄"], bins=[0, 25, 35, 45, 60, 120],
                                     labels=["<25", "25-35", "35-45", "45-60", "60+"])
order_fact["销售额"] = pd.to_numeric(order_fact["成交金额"], errors="coerce").fillna(0)
order_fact["零售额"] = pd.to_numeric(order_fact["零售金额"], errors="coerce").fillna(0)
order_fact["折扣率"] = np.where(order_fact["零售额"] > 0, order_fact["销售额"] / order_fact["零售额"], np.nan)

rep.log("\n【1】数据模型检查")
checks = {
    "零售单主键 订单id 唯一": orders["订单id"].is_unique,
    "店铺主键 店铺id 唯一": stores["店铺id"].is_unique,
    "员工主键 员工id 唯一": employees["员工id"].is_unique,
    "VIP主键 VIPid 唯一": vip["VIPid"].is_unique,
    "SKU主键 SKUid 唯一": sku["SKUid"].is_unique,
    "款号主键 款号id 唯一": style["款号id"].is_unique,
    "明细->订单未匹配行": int(fact["订单id"].isna().sum()),
    "明细->SKU未匹配行": int(fact["SKUid"].isna().sum()),
    "订单->店铺未匹配行": int(order_fact["店铺名称"].isna().sum()),
    "订单->员工未匹配行": int(order_fact["员工姓名"].isna().sum()),
}
for k, v in checks.items(): rep.log(f"  {k}: {v}")

total_sales = order_fact["销售额"].sum(); total_retail = order_fact["零售额"].sum()
order_count = order_fact["订单id"].nunique(); total_qty = pd.to_numeric(order_fact["数量_x"] if "数量_x" in order_fact else order_fact["数量"], errors="coerce").sum()
kpi = {
    "订单数": order_count,
    "销售数量": total_qty,
    "零售金额（原价）": total_retail,
    "成交金额（实收）": total_sales,
    "整体折扣率（实收/原价）": total_sales / total_retail if total_retail else np.nan,
    "客单价（平均订单金额）": total_sales / order_count if order_count else np.nan,
    "连带率（件数/订单数）": total_qty / order_count if order_count else np.nan,
    "会员订单数": int((order_fact["是否会员"] == "会员").sum()),
    "会员销售占比": order_fact.loc[order_fact["是否会员"] == "会员", "销售额"].sum() / total_sales if total_sales else np.nan,
}
rep.log("\n【2】核心KPI"); rep.table(pd.DataFrame({"指标": list(kpi), "值": list(kpi.values())}))

# 毛利（明细级）：成本只对成功匹配款号可算；无成本计为缺失
cost_sum = fact["成本金额"].sum(skipna=True)
matched_cost = fact["成本"].notna().sum()
fact["毛利"] = fact["成交金额"] - fact["成本金额"]
rep.log(f"\n【3】毛利口径：成本=款号表成本*明细数量；可计算成本明细 {matched_cost}/{len(fact)} 行")
rep.log(f"  明细成交金额合计={fact['成交金额'].sum():,.2f}，订单表成交金额合计={total_sales:,.2f}，差={fact['成交金额'].sum()-total_sales:,.2f}")
if matched_cost:
    gross = fact.loc[fact["成本"].notna(), "毛利"].sum()
    revenue_costable = fact.loc[fact["成本"].notna(), "成交金额"].sum()
    rep.log(f"  可计算成本部分毛利率={gross/revenue_costable if revenue_costable else np.nan:.4%}")
# 合同口径差异说明：订单头与明细可能金额口径不同，所有看板主指标采用订单表；明细用于商品结构。

# 店铺销售与目标
store_sales = order_fact.groupby(["店铺id", "店铺名称", "商圈", "店铺面积"], dropna=False).agg(
    订单数=("订单id", "nunique"), 销售数量=("数量", lambda s: pd.to_numeric(s, errors="coerce").sum()),
    成交金额=("销售额", "sum"), 零售金额=("零售额", "sum")).reset_index()
store_sales["客单价"] = store_sales["成交金额"] / store_sales["订单数"]
store_sales["连带率"] = store_sales["销售数量"] / store_sales["订单数"]
store_sales["坪效（销售额/面积）"] = store_sales["成交金额"] / store_sales["店铺面积"]
rep.log("\n【4】店铺业绩排名"); rep.table(store_sales.sort_values("成交金额", ascending=False).head(12).round(2))

# 员工销售
emp_sales = order_fact.groupby(["员工id", "员工姓名", "员工工号", "店铺id"], dropna=False).agg(
    订单数=("订单id", "nunique"), 成交金额=("销售额", "sum"), 零售金额=("零售额", "sum")).reset_index()
emp_sales["客单价"] = emp_sales["成交金额"] / emp_sales["订单数"]
rep.log("\n【5】员工业绩 Top10"); rep.table(emp_sales.sort_values("成交金额", ascending=False).head(10).round(2))

# 月度趋势
order_fact["月份"] = order_fact["订单日期"].dt.to_period("M").astype(str)
monthly = order_fact.groupby("月份", as_index=False).agg(
    订单数=("订单id", "nunique"), 成交金额=("销售额", "sum"), 零售金额=("零售额", "sum"))
monthly["折扣率"] = monthly["成交金额"] / monthly["零售金额"]
monthly["环比"] = monthly["成交金额"].pct_change()
rep.log("\n【6】月度销售趋势"); rep.table(monthly.tail(12).round(2))

# 会员分析
member = order_fact.groupby("是否会员").agg(订单数=("订单id", "nunique"), 成交金额=("销售额", "sum")).reset_index()
member["订单占比"] = member["订单数"] / member["订单数"].sum(); member["金额占比"] = member["成交金额"] / member["成交金额"].sum()
rep.log("\n【7】会员 vs 非会员"); rep.table(member.round(3))
gender = order_fact.groupby("性别").agg(订单数=("订单id", "nunique"), 成交金额=("销售额", "sum")).reset_index()
age_seg = order_fact.groupby("年龄段", observed=False).agg(订单数=("订单id", "nunique"), 成交金额=("销售额", "sum")).reset_index()
rep.log("\n【8】会员性别与年龄段"); rep.table(gender); rep.table(age_seg)
# 商品结构
style_sales = fact.groupby(["款号id", "品牌id", "年份id", "季节id", "大类id"], dropna=False).agg(
    明细行数=("订单明细id", "size"), 销售数量=("数量", lambda s: pd.to_numeric(s, errors="coerce").sum()),
    成交金额=("成交金额", "sum"), 零售金额=("零售金额", "sum")).reset_index()
style_sales["折扣率"] = style_sales["成交金额"] / style_sales["零售金额"]
rep.log("\n【9】款号销售 Top10"); rep.table(style_sales.sort_values("成交金额", ascending=False).head(10).round(2))

# 目标达成：店铺月目标表（按月+店铺），员工月目标表（按月+员工）
# 店铺月目标表 和员工月目标表以 年月(int) 匹配；订单头年月从订单日期提取为 YYYYMM
store_m = order_fact.copy(); store_m["月份键"] = store_m["订单日期"].dt.strftime("%Y%m").astype(int)
sm = store_m.groupby(["店铺id", "月份键"], as_index=False)["销售额"].sum().rename(columns={"销售额": "实际销售额"})
st = sm_target.copy(); st["年月"] = pd.to_numeric(st["年月"], errors="coerce").astype("Int64")
st = st.groupby(["店铺id", "年月"], as_index=False).agg(基础目标=("基础目标", "sum"), 挑战目标=("挑战目标", "sum"), 攀高目标=("攀高目标", "sum"))
store_target = sm.merge(st, left_on=["店铺id", "月份键"], right_on=["店铺id", "年月"], how="left")
store_target["基础达成率"] = store_target["实际销售额"] / store_target["基础目标"]
rep.log("\n【10】店铺月度目标达成（样本）"); rep.table(store_target.dropna(subset=["基础目标"]).head(12).round(3))
save_table(store_target, OUT, "store_monthly_target.csv")

em = store_m.groupby(["员工id", "月份键"], as_index=False)["销售额"].sum().rename(columns={"销售额": "实际销售额"})
et = em_target.copy(); et["年月"] = pd.to_numeric(et["年月"], errors="coerce").astype("Int64")
et = et.groupby(["员工id", "年月"], as_index=False).agg(基础目标=("基础目标", "sum"), 挑战目标=("挑战目标", "sum"), 攀高目标=("攀高目标", "sum"))
emp_target = em.merge(et, left_on=["员工id", "月份键"], right_on=["员工id", "年月"], how="left")
emp_target["基础达成率"] = emp_target["实际销售额"] / emp_target["基础目标"]
rep.log("员工月度目标达成（样本）"); rep.table(emp_target.dropna(subset=["基础目标"]).head(12).round(3))
save_table(emp_target, OUT, "employee_monthly_target.csv")

# 输出和图表
for name, df in {"kpi": pd.DataFrame({"指标": list(kpi), "值": list(kpi.values())}), "store_sales": store_sales,
                  "employee_sales": emp_sales, "monthly_sales": monthly, "member_summary": member,
                  "member_gender": gender, "member_age": age_seg, "style_sales": style_sales,
                  "orders_enriched": order_fact, "lines_enriched": fact}.items():
    save_table(df, OUT, f"{name}.csv")

fig, axes = plt.subplots(2, 2, figsize=(16, 10))
top_store = store_sales.sort_values("成交金额", ascending=False).head(10)
axes[0, 0].barh(top_store["店铺名称"], top_store["成交金额"], color="#4c78a8"); axes[0, 0].invert_yaxis(); axes[0, 0].set_title("店铺成交金额 Top10")
m = monthly.tail(18); axes[0, 1].plot(m["月份"], m["成交金额"], marker="o", color="#f58518"); axes[0, 1].set_title("月度成交金额趋势"); axes[0, 1].tick_params(axis="x", rotation=45)
axes[1, 0].bar(member["是否会员"], member["成交金额"], color=["#54a24b", "#e45756"]); axes[1, 0].set_title("会员 / 非会员成交金额")
axes[1, 1].pie(style_sales.groupby("大类id")["成交金额"].sum().sort_values(ascending=False).head(8), labels=[str(x) for x in style_sales.groupby("大类id")["成交金额"].sum().sort_values(ascending=False).head(8).index], autopct="%1.1f%%", startangle=90); axes[1, 1].set_title("按大类id成交金额构成（Top8）")
fig.tight_layout(); save_fig(fig, OUT, "case2_retail_dashboard.png")

rep.log("\n项目内涵：零售数据是典型星型模型——订单头/订单明细是粒度不同的事实表，必须避免重复汇总；店铺、员工、VIP、SKU、款号是维度。折扣率=实收/零售，连带率=件数/订单数，客单价=成交额/订单数，目标达成=实际/目标；DAX 的时间智能、关联筛选和度量可分别映射为日期字段、merge 维度、groupby 聚合。")
rep.save(); print("已输出：", OUT)

