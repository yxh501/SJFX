# -*- coding: utf-8 -*-
"""第13章：指标数据标准与维度管理（Excel 标准模板迁移为 Python 元数据校验）。
教材中的指标数据标准模板包含：标准定义、维度定义、维度值代码、维度树；基础数据标准模板以客户主题为例。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from cda_common import src, out_dir, Report, save_table

OUT = out_dir("ch13_indicator_management")
rep = Report("第13章：指标体系管理——指标数据标准与维度", OUT)

def read_two_row_header(file, sheet):
    raw = pd.read_excel(file, sheet_name=sheet, header=None)
    header = raw.iloc[1].fillna("").tolist()
    # 第二行是字段名；去除空列并对完全空列命名
    cols = []
    for i, v in enumerate(header):
        s = str(v).strip()
        cols.append(s if s and s != "nan" else f"未命名列_{i+1}")
    data = raw.iloc[2:].copy()
    data.columns = cols
    data = data.replace("", pd.NA).dropna(how="all")
    return data

f_metric = src("第13章 指标体系管理", "2、指标数据标准编制模板.xlsx")
metric_std = read_two_row_header(f_metric, "标准定义")
dim_def = pd.read_excel(f_metric, sheet_name="维度定义")
dim_val = pd.read_excel(f_metric, sheet_name="维度值代码定义")
dim_tree = pd.read_excel(f_metric, sheet_name="维度树-账户维度").dropna(how="all")

# 基础数据标准模板：客户主题为例（两行表头，第二行为字段）
f_base = src("第13章 指标体系管理", "1、基础数据标准编制模板.xlsx")
base_customer = read_two_row_header(f_base, "客户主题为例")
if "标准编号" in base_customer.columns:
    base_customer = base_customer[base_customer["标准编号"].notna()].reset_index(drop=True)

rep.log("\n【1】指标数据标准定义（标准定义 sheet）")
rep.log(f"行数={len(metric_std)}，字段数={len(metric_std.columns)}")
rep.table(metric_std.fillna("")[["编号", "中文名称", "指标业务含义", "指标业务口径", "计量单位", "指标类型", "数据类型", "维度"]])
rep.log("\n指标标准模板字段：" + "；".join(metric_std.columns.tolist()))
rep.log(f"编号唯一性：{metric_std['编号'].is_unique if '编号' in metric_std else '无编号列'}")

rep.log("\n【2】维度定义")
rep.table(dim_def.fillna(""))
rep.log("\n【3】维度值代码定义")
rep.table(dim_val.fillna(""))
rep.log("\n【4】维度树（账户维度，前 12 行）")
rep.table(dim_tree.head(12).fillna(""))

rep.log("\n【5】基础数据标准模板：客户主题为例")
rep.table(base_customer.fillna("")[["标准编号", "主题", "标准大类", "标准小类", "归口管理部门", "标准中文名称", "标准英文名称", "标准业务定义", "标准类型"]])

# 质量校验：关键字段非空、编号唯一；维度值编码必须出现在维度定义中
checks = []
if "编号" in metric_std:
    checks.append(("指标编号非空", int(metric_std["编号"].notna().sum()), len(metric_std)))
if "维度编码" in dim_val and "维度编号" in dim_def:
    codes = set(dim_def["维度编号"].dropna().astype(str))
    used = set(dim_val["维度编码"].dropna().astype(str))
    checks.append(("维度值编码与维度定义编号的交集（模板两表示例维度不同）", len(codes & used), len(used)))
if "标准编号" in base_customer:
    checks.append(("客户基础标准编号非空", int(base_customer["标准编号"].notna().sum()), len(base_customer)))
rep.log("\n【6】模板质量校验")
for name, good, total in checks:
    rep.log(f"  {name}: {good}/{total}")

save_table(metric_std, OUT, "ch13_metric_standards.csv")
save_table(dim_def, OUT, "ch13_dimension_definitions.csv")
save_table(dim_val, OUT, "ch13_dimension_value_codes.csv")
save_table(dim_tree, OUT, "ch13_dimension_tree_account.csv")
save_table(base_customer, OUT, "ch13_base_data_customer_example.csv")
rep.log("\n项目内涵：指标数据标准解决“同一个指标不同人口径不同”的问题；在 Python 实验中将模板转成 DataFrame，保留指标含义、业务口径、技术口径、维度、数据类型、来源和负责人等元数据，并做编号唯一性、字段完整性与维度值合法性校验。")
rep.save(); print("已输出：", OUT)
