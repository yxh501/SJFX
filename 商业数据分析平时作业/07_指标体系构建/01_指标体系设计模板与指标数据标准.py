# -*- coding: utf-8 -*-
"""第7章 指标体系构建 + 第13章 指标数据标准模板（Excel 模板读取、校验与规范化）。
Power BI 的模型度量前面已有案例；本章重点是理解“指标口径/维度/计算公式/标准模板”的管理。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from cda_common import src, out_dir, Report, save_table

OUT = out_dir("ch07_ch13_indicator_system")
rep = Report("第7章/第13章：指标体系与指标数据标准", OUT)

# ===== 第7章 指标体系设计模板 =====
rep.log("\n==================== A. 第7章 指标体系设计模板 ====================")
f7 = src("第7章 指标体系构建方法", "1、指标体系设计模板.xlsx")
step1 = pd.read_excel(f7, sheet_name="Step1")
step2 = pd.read_excel(f7, sheet_name="Step2")
rep.log(f"Step1 空模板列：{list(step1.columns)}；行数={len(step1)}（这是供填写的模板，空表本身合理）")
step2 = step2.rename(columns={step2.columns[0]: "指标层级"})
step2 = step2.dropna(how="all")
rep.log(f"\nStep2 指标清单：{len(step2)} 行")
rep.table(step2[["指标层级", "指标名称（KPI)", "计算规则", "值", "口径", "事件", "维度", "指标类型"]].fillna(""))
# 指标树：一级 KPI、二级转化指标、三级明细（按模板层级列）
def level_of(row):
    lv = row.get("指标层级")
    if pd.notna(lv): return str(lv).strip()
    name = str(row.get("指标名称（KPI)", ""))
    if "转化率" in name or "通过率" in name: return "比率/转化指标"
    return "基础/派生指标"
kpi_catalog = step2.copy(); kpi_catalog["解析层级"] = kpi_catalog.apply(level_of, axis=1)
rep.log("\n指标口径解析："); rep.table(kpi_catalog[["指标名称（KPI)", "计算规则", "值", "事件", "维度", "指标类型", "解析层级"]].fillna(""))
# 校验模板完整性：关键字段不能为空
required = ["指标名称（KPI)", "计算规则", "口径", "事件", "维度", "指标类型"]
for c in required:
    miss = kpi_catalog[c].isna().sum()
    rep.log(f"字段【{c}】缺失数={miss}")
# 抽取出转化类指标并生成口径字典
transform_metrics = kpi_catalog[kpi_catalog["指标名称（KPI)"].astype(str).str.contains("转化率|通过率|申请量|用户数", regex=True)].copy()
rep.log("\n转化/核心指标抽取："); rep.table(transform_metrics[["指标名称（KPI)", "计算规则", "口径", "维度"]].fillna(""))
save_table(kpi_catalog, OUT, "ch07_kpi_catalog.csv")

# ===== 第13章 标准模板 =====
rep.log("\n==================== B. 第13章 基础数据标准与指标数据标准模板 ====================")
f13a = src("第13章 指标体系管理", "1、基础数据标准编制模板.xlsx")
f13b = src("第13章 指标体系管理", "2、指标数据标准编制模板.xlsx")
# 读取指标标准定义：前几行是多级表头，做扁平化
raw13 = pd.read_excel(f13b, sheet_name="标准定义", header=[1, 2])
# 检查 MultiIndex 列并展平
def flatten_col(c):
    return "｜".join(str(x) for x in c if str(x) != "nan").strip()
raw13.columns = [flatten_col(c) for c in raw13.columns]
rep.log(f"指标标准定义（多层表头扁平化后）：{raw13.shape}")
rep.log("字段：" + "；".join(raw13.columns.tolist()))
rep.table(raw13.dropna(how="all").head(10).fillna(""))
dim = pd.read_excel(f13b, sheet_name="维度定义")
dimv = pd.read_excel(f13b, sheet_name="维度值代码定义")
dimtree = pd.read_excel(f13b, sheet_name="维度树-账户维度")
rep.log(f"\n维度定义 {dim.shape}：字段 {list(dim.columns)}"); rep.table(dim.head(10).fillna(""))
rep.log(f"\n维度值代码定义 {dimv.shape}：字段 {list(dimv.columns)}"); rep.table(dimv.head(10).fillna(""))
rep.log(f"\n维度树（账户维度）{dimtree.shape}：字段 {list(dimtree.columns)}")
# 标准校验：编号唯一、名称非空、维度编码一致
for df, key, name in [(dim, "维度编号", "维度定义"), (dimv, "维度编码", "维度值代码")]:
    if key in df.columns:
        rep.log(f"{name}：{key} 唯一={df[key].dropna().is_unique}，缺失值={df[key].isna().sum()}")
# 读取基础数据标准模板（客户主题）检查
xl_a = pd.ExcelFile(f13a)
rep.log("\n基础数据标准模板 sheets：" + str(xl_a.sheet_names))
for sn in xl_a.sheet_names:
    d = xl_a.parse(sn, nrows=5)
    rep.log(f"  {sn}: {d.shape} 字段={list(d.columns)[:10]}")
# 输出第13章模板元数据
save_table(dim, OUT, "ch13_dimension_definitions.csv")
save_table(dimv, OUT, "ch13_dimension_value_codes.csv")
save_table(raw13.dropna(how="all"), OUT, "ch13_metric_standards.csv")
save_table(dimtree, OUT, "ch13_dimension_tree_account.csv")

rep.log("\n项目内涵：指标体系不是“多画几个图”，而是把业务目标拆成一级KPI→二级驱动指标→三级过程指标，并写清计算规则、口径、事件、维度、关联指标、数据标准；在 Python 中可用 DataFrame 字典管理这些元数据，并用真实数据计算指标，保持与报表口径一致。")
rep.save(); print("已输出：", OUT)
