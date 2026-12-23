# -*- coding: utf-8 -*-
"""第2章：Power Query ETL（拆分/清洗/横向合并/纵向追加）与人力、学生考试案例。
将 Power BI 中的数据导入/转换/建模/DAX 度量思路用 pandas 表达。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

OUT = out_dir("ch02_powerbi_etl_hr_student")
rep = Report("第2章：Power BI ETL 与人力/学生案例", OUT)
pb = ("第2章 数据分析方法", "5、PowerBI基本操作")
etl = pb + ("ETL练习文件", "ETL演示数据")
merge = pb + ("ETL练习文件", "合并演示数据")

# ===== 1 Power Query 拆分列 =====
rep.log("\n【1】拆分列（Split Column）：订单号拆分为多笔订单")
split = pd.read_excel(src(*etl, "拆分列示例数据.xlsx"), sheet_name="Sheet2")
split["订单号列表"] = split["订单号"].str.split(",")
exploded = split.explode("订单号列表").rename(columns={"订单号列表": "单笔订单号"}).reset_index(drop=True)
rep.log("原表一行含逗号分隔的多个订单号，拆分后一行一笔订单：")
rep.table(exploded[["单笔订单号", "客户姓名", "商品名称", "数量"]])
rep.log("Power Query: 选择列→拆分列→按分隔符逗号→拆分为行；Python: str.split() + DataFrame.explode()。")
save_table(exploded, OUT, "etl_split_orders.csv")

# ===== 2 数据清洗 =====
rep.log("\n【2】数据清洗（Data Cleaning）")
clean_raw = pd.read_excel(src(*etl, "数据清洗示例数据.xlsx"), sheet_name="sheet1", header=1)
clean_raw = clean_raw.dropna(how="all").copy()
rep.log(f"原始行数={len(clean_raw)}，列数={len(clean_raw.columns)}")
clean_raw["实付金额"] = pd.to_numeric(clean_raw["实付金额"], errors="coerce")
clean_raw["下单数量"] = pd.to_numeric(clean_raw["下单数量"], errors="coerce")
clean_raw["商品id"] = pd.to_numeric(clean_raw["商品id"], errors="coerce")
rep.log("缺失值与异常检查：")
rep.table(pd.DataFrame({"缺失数": clean_raw.isna().sum(), "空文本数": (clean_raw.astype(str) == "").sum()}))
cleaned = clean_raw.drop_duplicates("订单号").copy()
# 规范化日期与时间
cleaned["订单日期"] = pd.to_datetime(cleaned["order_date"], errors="coerce").dt.normalize()
cleaned["订单时间"] = cleaned["order_time"].astype(str).str.strip()
# 商品id 转整数（可空整数）
cleaned["商品id"] = cleaned["商品id"].round().astype("Int64")
# 处理异常：金额为0/数量<=0/商品id缺失标记
invalid = ((cleaned["实付金额"].fillna(0) <= 0) | (cleaned["下单数量"].fillna(0) <= 0) | cleaned["商品id"].isna())
cleaned["异常订单"] = np.where(invalid, "是", "否")
cleaned["一级类别"] = cleaned["一级类别"].replace("未知", np.nan).fillna("未分类")
cleaned["商品名称"] = cleaned["商品名称"].fillna("未知商品")
rep.log(f"去重后行数={len(cleaned)}，异常/零元订单数={invalid.sum()}")
rep.table(cleaned.loc[invalid, ["订单号","实付金额","下单数量","商品id","一级类别"]].head(10))
rep.log("Power Query: 删除重复行、更改类型、替换错误、填充空值、删除/保留异常；Python 对应 drop_duplicates、astype、isna、where/np.where。")
save_table(cleaned, OUT, "etl_cleaned_orders.csv")

# ===== 3 横向合并 =====
rep.log("\n【3】横向合并（Merge/Join）：学生选课数据")
merge_file = src(*merge, "BI横向合并练习文件 .xlsx")
students = pd.read_excel(merge_file, sheet_name="学生表")
courses = pd.read_excel(merge_file, sheet_name="课程表")
electives = pd.read_excel(merge_file, sheet_name="选课表")
# 三表连接：学号匹配学生，课程号匹配课程
electives_full = (electives.merge(students, on="学号", how="left")
                  .merge(courses, on="课程号", how="left"))
rep.log(f"选课记录 {len(electives)} 条；合并后字段={list(electives_full.columns)}")
rep.table(electives_full.head(10))
rep.log("Power Query 横向合并相当于 SQL JOIN；右表字段按主键带过来，关系是一对多时需注意主键唯一性。")
save_table(electives_full, OUT, "etl_merge_students_courses.csv")

# ===== 4 纵向追加 =====
rep.log("\n【4】纵向追加（Append）：季度数据合并")
q1 = pd.read_excel(src(*merge, "纵向合并演示-各字段名称一致.xlsx"), sheet_name="第一季度")
q2 = pd.read_excel(src(*merge, "纵向合并演示-各字段名称一致.xlsx"), sheet_name="第二季度")
q1["季度"] = "Q1"; q2["季度"] = "Q2"
appended = pd.concat([q1, q2], ignore_index=True)
rep.table(appended); save_table(appended, OUT, "etl_append_quarters.csv")
rep.log("Power Query 追加查询=按列名纵向堆叠；字段名称不一致时要先重命名/对齐，再 append。")

# ===== 5 创建数据模型：星型模型 + DAX 度量 =====
rep.log("\n【5】数据模型与 DAX 度量（星型模型：销售业绩为中心事实表）")
model_file = src(*pb, "创建数据模型示例.xlsx")
sales = pd.read_excel(model_file, sheet_name="销售业绩表")
cust = pd.read_excel(model_file, sheet_name="客户信息表")
city = pd.read_excel(model_file, sheet_name="城市信息表")
prod = pd.read_excel(model_file, sheet_name="产品信息表")
fact = (sales.merge(cust, on="客户ID", how="left")
        .merge(city, on="城市编号", how="left")
        .merge(prod, on="产品编号", how="left"))
rep.log(f"事实表 {len(sales)} 行；连接后行数 {len(fact)}（检查：{len(fact)-len(sales)} 行膨胀）")
rep.log("DAX 度量口径（Python 聚合等价）：")
dax = {
    "销售总额": fact["金额（$M）"].sum(),
    "客户数（DISTINCTCOUNT）": fact["客户ID"].nunique(),
    "产品销售数": fact["产品编号"].nunique(),
    "平均单笔金额": fact["金额（$M）"].mean(),
    "按区域销售": fact.groupby("区域名")["金额（$M）"].sum().to_dict(),
    "按产品类型销售": fact.groupby("产品类型")["金额（$M）"].sum().to_dict(),
}
for k, v in dax.items(): rep.log(f"  {k}: {v}")
rep.log("项目内涵：模型关系遵循“一筛多”（维度表主键唯一，筛选自动传播到事实表）；Python merge 前要检查维度键唯一，防止多对多导致行数膨胀。")
save_table(fact.groupby(["区域名", "城市名"])["金额（$M）"].sum().reset_index(), OUT, "model_sales_by_city.csv")
save_table(fact.groupby("产品类型")["金额（$M）"].sum().reset_index(), OUT, "model_sales_by_product.csv")

# ===== 6 人力案例 =====
rep.log("\n【6】函数练习：人力资源看板")
emp_file = src(*pb, "函数练习文件", "人力案例", "员工信息.xlsx")
e = pd.read_excel(emp_file, sheet_name="员工信息")
for c in ["出生日期", "入职日期", "离职日期"]:
    e[c] = pd.to_datetime(e[c], errors="coerce")
# 数据建模中的常用派生列（DAX / Power Query 计算列）
ref_date = pd.Timestamp("2025-02-01")
e["年龄"] = ((ref_date - e["出生日期"]).dt.days / 365.25).round(0)
e["工龄"] = ((ref_date - e["入职日期"]).dt.days / 365.25).round(1)
active = e[e["员工状态"] == "在职"].copy()
rep.log(f"员工总数={len(e)}，在职={len(active)}，离职={len(e)-len(active)}")
dept = active.groupby("部门").agg(在职人数=("员工工号", "nunique"), 平均职级=("职级", "mean"), 平均工龄=("工龄", "mean")).sort_values("在职人数", ascending=False)
rep.log("各部门在职人数、平均职级与平均工龄："); rep.table(dept.round(2))
gender = active["性别"].value_counts().rename_axis("性别").reset_index(name="人数")
rep.log("在职员工性别构成："); rep.table(gender)
edu = active["文化程度"].value_counts().rename_axis("文化程度").reset_index(name="人数")
rep.log("在职员工学历构成："); rep.table(edu)
rep.log("DAX 对应：COUNTROWS(员工信息)、CALCULATE(COUNTROWS(...), 员工状态=\"在职\")、DIVIDE 离职人数/总人数；Python 用布尔筛选、分组聚合与比率变量实现。")
fig, axes = plt.subplots(1, 2, figsize=(13, 5))
axes[0].barh(dept.index, dept["在职人数"], color="#4c78a8"); axes[0].invert_yaxis(); axes[0].set_title("各部门在职人数")
axes[1].pie(edu["人数"], labels=edu["文化程度"], autopct="%1.1f%%", startangle=90); axes[1].set_title("在职员工学历构成")
fig.tight_layout(); save_fig(fig, OUT, "hr_dashboard.png")
save_table(dept.reset_index(), OUT, "hr_department.csv"); save_table(e, OUT, "hr_employees_enriched.csv")

# ===== 7 学生考试案例 =====
rep.log("\n【7】函数练习：学生考试案例分析")
exam = pd.read_excel(src(*pb, "函数练习文件", "学生考试案例", "考试记录.xlsx"), sheet_name="考试记录")
sinfo = pd.read_excel(src(*pb, "函数练习文件", "学生考试案例", "学生及老师信息.xlsx"), sheet_name="学生信息")
teacher = pd.read_excel(src(*pb, "函数练习文件", "学生考试案例", "学生及老师信息.xlsx"), sheet_name="教师信息")
exam = exam.merge(sinfo, on="学号", how="left")
exam = exam.rename(columns={"性别(1男生,2女生)": "性别编码"})
exam["性别"] = exam["性别编码"].map({1: "男", 2: "女"})
for sub in ["语文", "数学", "英语"]: exam[sub] = pd.to_numeric(exam[sub], errors="coerce")
exam["总分"] = exam[["语文","数学","英语"]].sum(axis=1)
exam["平均分"] = exam[["语文","数学","英语"]].mean(axis=1).round(2)
exam["是否及格"] = np.where((exam[["语文","数学","英语"]] >= 60).all(axis=1), "及格", "不及格")
class_teacher = teacher.set_index("班级")["班主任姓名"].to_dict()
exam["班主任"] = exam["班级"].map(class_teacher)
rep.log("各科统计（平均/最高/最低/及格人数）：")
subject_stats = pd.DataFrame({s: {"平均分": exam[s].mean(), "最高分": exam[s].max(), "最低分": exam[s].min(), "及格人数": (exam[s]>=60).sum()} for s in ["语文","数学","英语"]}).T
rep.table(subject_stats.round(2))
rep.log("按班级汇总：")
class_stats = exam.groupby("班级").agg(人数=("学号","nunique"), 语文均分=("语文","mean"), 数学均分=("数学","mean"), 英语均分=("英语","mean"), 总分均分=("总分","mean")).round(2)
rep.table(class_stats)
rep.log("DAX 对应：SUM/AVERAGE/COUNTROWS、FILTER 成绩>=60、RANKX 排名、LOOKUPVALUE/RELATED 取班主任；Python 用列运算、groupby 与 map。")
save_table(exam, OUT, "students_scores_enriched.csv"); save_table(class_stats.reset_index(), OUT, "students_class_summary.csv")
fig, ax = plt.subplots(figsize=(9, 5))
exam[["语文","数学","英语"]].mean().plot(kind="bar", ax=ax, color=["#4c78a8","#f58518","#54a24b"])
ax.set_ylabel("平均分"); ax.set_title("学生各科平均成绩"); ax.tick_params(axis="x", rotation=0)
save_fig(fig, OUT, "student_scores.png")

rep.log("\n小结：ETL 是“把多源、脏、分散数据变成可用表”的过程：拆分/清洗/合并/追加；之后按维度建模并用度量表达指标逻辑。")
rep.save(); print("已输出：", OUT)
