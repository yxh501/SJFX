# -*- coding: utf-8 -*-
"""第2章：Excel/WPS 电子表格函数与查找引用练习的 Python 等价实现。
核心思想：Excel 公式依赖单元格区域；Python 用 Series/DataFrame 向量化或函数封装，
把“可复制到整列的公式”变成可读可测的函数，并保留输入—输出数据便于对照。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import calendar
import re
from datetime import date, datetime, timedelta
import numpy as np
import pandas as pd
from cda_common import src, out_dir, Report, save_table

OUT = out_dir("ch02_excel_functions")
rep = Report("第2章：Excel/WPS 函数迁移（IF/SUMIF/日期/查找引用）", OUT)
base = ("第2章 数据分析方法", "4、EXCEL基础操作")
f_common = src(*base, "1、电子表格常用函数（WPS和EXCEL）.xlsx")
f_lookup = src(*base, "2、电子表格查找引用函数（WPS和EXCEL）.xlsx")

# ===== 1 常用函数与 IF/AND/OR =====
rep.log("\n【1】数学/统计函数与 IF+AND+OR（学生成绩评价）")
stu = pd.read_excel(f_common, sheet_name="1IF+AND+OR例子")
rep.log("学生成绩表：")
rep.table(stu.head(8))
for col in ["数学", "计算机", "英语"]:
    stu[col] = pd.to_numeric(stu[col], errors="coerce")
stu["三门均通过(>=60)"] = np.where((stu[["数学","计算机","英语"]] >= 60).all(axis=1), "通过", "未通过")
stu["至少一门通过"] = np.where((stu[["数学","计算机","英语"]] >= 60).any(axis=1), "通过", "未通过")
rep.table(stu[["学号","姓名","数学","计算机","英语","三门均通过(>=60)","至少一门通过"]])
rep.log("Excel: =IF(AND(数学>=60,计算机>=60,英语>=60),\"通过\",\"未通过\")；Python: (df[科目]>=60).all(axis=1) 向量化判断。")

# ===== 2 阶梯水电气费 =====
rep.log("\n【2】阶梯水电气费（IF 多条件/阶梯累进）")
def tier_cost(usage, bounds, prices):
    """bounds: [(upper1), (upper2), ...] 最后一段无上限；prices 为各段单价。"""
    cost = 0.0; prev = 0.0
    for upper, price in zip(bounds + [float("inf")], prices):
        qty = min(usage, upper) - prev
        if qty > 0: cost += qty * price
        prev = upper
        if usage <= upper: break
    return cost

u = pd.read_excel(f_common, sheet_name="2IF-水电气费", header=1, nrows=4)
u = u.dropna(how="all").copy()
u = u.rename(columns={u.columns[0]: "门牌号", u.columns[1]: "水用量", u.columns[2]: "电用量", u.columns[3]: "气用量"})
for c in ["水用量","电用量","气用量"]: u[c] = pd.to_numeric(u[c], errors="coerce")
u["水费"] = u["水用量"].apply(lambda x: tier_cost(x, [120, 176], [2.07, 4.07, 6.07]))
u["电费"] = u["电用量"].apply(lambda x: tier_cost(x, [240, 400], [0.4883, 0.5383, 0.7883]))
# 模板仅给出气费单价 3.27 元/立方米，未给阶梯阈值，按统一单价计算并说明
u["气费"] = u["气用量"] * 3.27
u["总费用"] = u["水费"] + u["电费"] + u["气费"]
rep.log("阶梯规则：水 <=120 /121-176 />176 吨分别 2.07/4.07/6.07；电 <=240 /241-400 />400 度分别 0.4883/0.5383/0.7883；气模板只给单价 3.27。按“超出部分分级计价”计算：")
rep.table(u.round(2))
save_table(u, OUT, "utility_bills.csv")
rep.log("项目内涵：阶梯计费不是一档单价乘全部用量，而是先扣满低档额度、超出部分进入下一档；IF 嵌套/LOOKUP 式阈值判断可迁移为函数与 apply。")

# ===== 3 COUNTIF 考勤 =====
rep.log("\n【3】COUNTIF：统计迟到/旷课次数")
att = pd.read_excel(f_common, sheet_name="3COUNTIF-统计", header=1)
att = att.dropna(how="all")
att = att.rename(columns={att.columns[0]: "学号"})
status_cols = [c for c in att.columns if isinstance(c, (int, float)) or str(c).isdigit() or isinstance(c, (datetime, pd.Timestamp))]
# 把除学号和统计列以外的状态列都纳入（表头为日期序列号）
status_cols = [c for c in att.columns[1:] if c not in ["迟到次数", "旷课次数"]]
att["迟到次数(b)"] = (att[status_cols] == "b").sum(axis=1)
att["旷课次数(c)"] = (att[status_cols] == "c").sum(axis=1)
rep.table(att[["学号", "迟到次数(b)", "旷课次数(c)"]].head(10))
save_table(att[["学号", "迟到次数(b)", "旷课次数(c)"]], OUT, "attendance_countif.csv")
rep.log("Excel COUNTIF 统计满足单一条件的单元格个数；Python 用 (df==值).sum(axis=1) 按行统计。")

# ===== 4 SUMIF 借贷核对 =====
rep.log("\n【4】SUMIF：按会计方向与科目汇总金额")
ledger = pd.read_excel(f_common, sheet_name="4借贷-sumif", header=1).dropna(how="all")
ledger = ledger.iloc[:, :9].copy(); ledger.columns = ["传票号码","传票日期","会计科目","借/贷","银行名称","支票号码","客户名称","金额","摘要"]
ledger["金额"] = pd.to_numeric(ledger["金额"], errors="coerce")
pivot = ledger.pivot_table(index="会计科目", columns="借/贷", values="金额", aggfunc="sum", fill_value=0)
pivot["借贷差额"] = pivot.get("借", 0) - pivot.get("贷", 0)
rep.table(pivot); save_table(pivot.reset_index(), OUT, "ledger_sumif_pivot.csv")
rep.log("Excel SUMIF 按条件求和，SUMIFS 多条件求和；Python 用 pivot_table 或 groupby().sum()，便于同时生成汇总矩阵。")

# ===== 5 日期函数 =====
rep.log("\n【5】日期函数：月末、天数、工作日、闰年、转正日期")
dates = pd.read_excel(f_common, sheet_name="5最后1天等").iloc[:, :2].dropna(how="all")
dates.columns = ["签订日期", "该月最后一天"]; dates["签订日期"] = pd.to_datetime(dates["签订日期"], errors="coerce")
dates = dates.dropna(subset=["签订日期"])
dates["该月有多少天"] = dates["签订日期"].apply(lambda d: calendar.monthrange(d.year, d.month)[1])
dates["该月最后一天"] = dates["签订日期"].apply(lambda d: pd.Timestamp(d.year, d.month, calendar.monthrange(d.year, d.month)[1]))
rep.table(dates.head(8)); save_table(dates, OUT, "date_month_end.csv")

# 节假日表
cal_sheet = pd.read_excel(f_common, sheet_name="6计算日期", header=None)
holidays = set()
for _, row in cal_sheet.iloc[4:, 3:5].iterrows():
    v = row.iloc[0]
    if isinstance(v, (datetime, pd.Timestamp, date)):
        holidays.add(pd.Timestamp(v).normalize())
start, end = pd.Timestamp("2017-09-30"), pd.Timestamp("2017-10-20")
all_days = pd.date_range(start, end, freq="D")
workdays = [d for d in all_days if d.weekday() < 5 and d not in holidays]
rep.log(f"2017-09-30 至 2017-10-20 按工作表节假日列表统计工作日：{len(workdays)} 天")
rep.table(pd.DataFrame({"日期": workdays}).head(15))
rep.log("Excel NETWORKDAYS/WORKDAY/WEEKDAY/EDATE；Python 用 pandas.date_range、Timestamp.weekday、calender.monthrange 等实现，节假日需显式维护日历。")

# 闰年
years = pd.read_excel(f_common, sheet_name="7MOD判断闰年").iloc[:, :2].dropna(how="all")
years.columns = ["年份", "是否闰年"]; years["年份"] = pd.to_numeric(years["年份"], errors="coerce"); years = years.dropna(subset=["年份"])
years["是否闰年"] = years["年份"].apply(lambda y: (int(y) % 4 == 0 and int(y) % 100 != 0) or int(y) % 400 == 0).map({True:"闰年", False:"平年"})
rep.table(years.head(10)); save_table(years, OUT, "leap_years.csv")

# 手机号脱敏（REPLACE 8-10 位）
phones = pd.read_excel(f_common, sheet_name="8隐藏几位手机号").iloc[:, :2].dropna(how="all")
phones.columns = ["手机号", "隐藏8-10位"]; phones["手机号"] = phones["手机号"].astype(str)
def mask_phone(p):
    s = re.sub(r"\D", "", p)
    return s[:7] + "****" + s[11:] if len(s) >= 11 else p
phones["隐藏8-10位"] = phones["手机号"].map(mask_phone)
rep.table(phones.head(8)); save_table(phones, OUT, "masked_phones.csv")
rep.log("Excel REPLACE(手机号,8,3,\"****\")；Python 对字符串切片/正则替换，适用于批量脱敏。")

# ===== 6 查找引用函数 =====
rep.log("\n【6】VLOOKUP/OFFSET/INDEX+MATCH/INDIRECT（查找与引用）")
# 精确查找
sale = pd.read_excel(f_lookup, sheet_name="1.VLOOKUP精确查找").iloc[:, :10]
sale.columns = [str(c) for c in sale.columns]
left = sale.iloc[:, :5].copy(); left.columns = ["商品编码","商品名称","日期","销售数量","销售金额"]
right = sale.iloc[:, 6:9].copy(); right.columns = ["商品编码","商品名称","_x"]
right = right.dropna(subset=["商品编码", "商品名称"])
right["商品编码"] = pd.to_numeric(right["商品编码"], errors="coerce")
left["商品编码"] = pd.to_numeric(left["商品编码"], errors="coerce")
lookup_map = right.drop_duplicates("商品编码").set_index("商品编码")["商品名称"]
left["商品名称"] = left["商品编码"].map(lookup_map)
rep.table(left.head(8)); save_table(left, OUT, "vlookup_exact_goods.csv")
rep.log("Excel VLOOKUP 精确匹配等价于字典映射 map；Python 用 merge 一次性匹配更高效。")

# 近似查找
ap = pd.read_excel(f_lookup, sheet_name="1.VLOOKUP近似查找")
score = pd.to_numeric(ap["心中评分"], errors="coerce")
threshold = pd.DataFrame({"评分": pd.to_numeric(ap["评分"], errors="coerce"), "行动": ap["行动"]}).dropna()
threshold = threshold.sort_values("评分")
# 近似查找：取小于等于评分的最大阈值（向下匹配）
def approximate_lookup(v):
    candidates = threshold[threshold["评分"] <= v]
    return candidates.iloc[-1]["行动"] if len(candidates) else None
approx_result = pd.DataFrame({"序号": ap.iloc[:, 0], "姓名称呼": ap.iloc[:, 1], "心中评分": score})
approx_result["对应行动"] = approx_result["心中评分"].apply(approximate_lookup)
rep.table(approx_result); save_table(approx_result, OUT, "lookup_approximate.csv")
rep.log("近似匹配要求阈值表升序，返回不大于查找值的最大档位；Python 用 searchsorted 或条件筛选取最大阈值。")

# INDEX+MATCH 品类查找
cat = pd.read_excel(f_lookup, sheet_name="3.查找品类名称").iloc[:, :9]
cat.columns = [str(c) for c in cat.columns]
items = cat.iloc[:, :3].copy(); items.columns = ["商品名称","品类编号","品类名称"]
cats = cat.iloc[:, 4:6].copy(); cats.columns = ["品类名称","品类编号"]; cats = cats.dropna()
cat_map = cats.set_index("品类编号")["品类名称"].to_dict()
items["品类编号"] = pd.to_numeric(items["品类编号"], errors="coerce")
items["品类名称"] = items["品类编号"].map(cat_map)
rep.table(items.head(8)); save_table(items, OUT, "lookup_category.csv")
rep.log("Excel INDEX+MATCH 可双向查找；Python 用 dict 映射或 DataFrame.map/merge，避免硬编码列号。")

# 二级联动：省份→城市（INDIRECT 动态区域）
area = pd.read_excel(f_lookup, sheet_name="行政区划分", header=None)
province_city = {}
for col in area.columns:
    province = area.iloc[0, col]
    cities = [x for x in area.iloc[1:, col].dropna().tolist() if str(x).strip()]
    if pd.notna(province) and cities:
        province_city[str(province)] = [str(c) for c in cities]
rep.log("省份-城市二级联动字典：")
for prov in list(province_city)[:6]:
    rep.log(f"  {prov}: {', '.join(province_city[prov][:6])}")
save_table(pd.DataFrame([(p,c) for p,cs in province_city.items() for c in cs], columns=["省/直辖市/自治区","关联的市/区"]), OUT, "province_city_linkage.csv")
rep.log("Excel 用定义名称+INDIRECT 实现二级下拉联动；Python 用嵌套字典/列表实现，Web 前端中用 onChange 根据父选项渲染子选项。")

rep.log("\n小结：常用公式不是孤立记忆语法，而是四类逻辑：条件判断(IF/AND/OR)、聚合统计(COUNTIF/SUMIF/透视)、日期时间(WORKDAY/EDATE)、查找引用(VLOOKUP/INDEX+MATCH/INDIRECT)。")
rep.save(); print("已输出：", OUT)
