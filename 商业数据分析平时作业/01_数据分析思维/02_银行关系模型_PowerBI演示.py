# -*- coding: utf-8 -*-
"""第1章 关系模型演示：Bank 数据的关系型数据模型（Power BI→Python）。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, read_csv_auto, Report, save_fig, save_table

OUT = out_dir("ch01_bank_relationship")
rep = Report("第1章：Bank 数据关系模型（Power BI→Python）", OUT)
base = ("第1章 数据分析思维", "关系模型演示-不建议用poweBI操作关系型数据模型")

accounts = read_csv_auto(src(*base, "accounts.csv"))
clients = read_csv_auto(src(*base, "clients.csv"))
disp = read_csv_auto(src(*base, "disp.csv"))
card = read_csv_auto(src(*base, "card.csv"))
loans = read_csv_auto(src(*base, "loans.csv"))
district = read_csv_auto(src(*base, "district.csv"))

rep.log(f"表规模：accounts={len(accounts):,}, clients={len(clients):,}, disp={len(disp):,}, "
        f"card={len(card):,}, loans={len(loans):,}, district={len(district):,}")
rep.log("关系理解：一个客户可有多个账户、一个账户可有多个客户（通过 disp 多对多桥表）；"
        "账户是 card、loans、trans 的核心关联键（一账户对多卡/多交易）。")

# 主键/重复检查
for name, df, key in [("accounts", accounts, "account_id"), ("clients", clients, "client_id"),
                      ("disp", disp, "disp_id"), ("card", card, "card_id"), ("loans", loans, "loan_id")]:
    rep.log(f"{name}.{key} 重复数：{df[key].duplicated().sum()}")

# 多对多关系：客户-账户
client_accounts = disp.groupby("client_id")["account_id"].nunique()
account_clients = disp.groupby("account_id")["client_id"].nunique()
rep.log(f"客户账户数：平均 {client_accounts.mean():.2f}，最多 {client_accounts.max()}；"
        f"账户客户数：平均 {account_clients.mean():.2f}，最多 {account_clients.max()}；"
        f"多客户共享账户数 {(account_clients > 1).sum()}")

# 信用卡类型 × 持卡人性别（Power BI 演示：默认全连接会出现空白组，分析时应排除无卡客户）
card_client = (card.merge(disp[["disp_id", "client_id"]], on="disp_id", how="left")
                   .merge(clients[["client_id", "sex"]], on="client_id", how="left"))
card_sex_type = pd.crosstab(card_client["sex"], card_client["type"])
rep.log("\n信用卡类型 × 客户性别（一手卡一行；空白指无卡客户，关系图演示中排除）：")
rep.table(card_sex_type)
# 按客户去重统计
unique_card = card_client.drop_duplicates(["client_id", "type"])
card_sex_unique = pd.crosstab(unique_card["sex"], unique_card["type"])
rep.log("\n按客户去重后的持卡类型：")
rep.table(card_sex_unique)

# 贷款年份 × 性别：loans -> accounts -> disp -> clients
loan_client = (loans.merge(accounts[["account_id"]], on="account_id", how="left")
                    .merge(disp[["account_id", "client_id"]], on="account_id", how="left")
                    .merge(clients[["client_id", "sex"]], on="client_id", how="left"))
loan_client["year"] = pd.to_datetime(loan_client["date"], errors="coerce").dt.year
loan_by_year = loan_client.groupby("year").agg(贷款笔数=("loan_id", "nunique"), 贷款金额=("amount", "sum"), 平均金额=("amount", "mean"))
loan_year_sex = pd.crosstab(loan_client["year"], loan_client["sex"])
rep.log("\n贷款年份汇总：")
rep.table(loan_by_year)
rep.log("\n每年新增贷款的客户性别分布（按 disp 关联）：")
rep.table(loan_year_sex)

# 交易表很大：流式读取前 10 万行用于结构/金额摘要，不复制 60MB 原文件
trans_sample = read_csv_auto(src(*base, "trans.csv"), nrows=100000)
trans_sample["amount"] = pd.to_numeric(trans_sample["amount"].astype(str).str.replace(",", ""), errors="coerce")
trans_sample["balance"] = pd.to_numeric(trans_sample["balance"].astype(str).str.replace(",", ""), errors="coerce")
trans_summary = trans_sample.groupby("type").agg(笔数=("amount", "size"), 金额合计=("amount", "sum"), 平均余额=("balance", "mean"))
rep.log("\ntrans.csv 前10万行交易摘要（完整表约105.6万行，脚本只抽样读取以控制运行时间）：")
rep.table(trans_summary)
rep.log("说明：Bank 数据中交易表 Trans 与账户表 Accounts 通过 account_id 一对多；"
        "实际业务分析应先清洗账户主键再建立关系，而不是直接做无控制的全连接。")

save_table(card_sex_type.reset_index(), OUT, "card_type_by_sex.csv")
save_table(loan_by_year.reset_index(), OUT, "loan_by_year.csv")
save_table(loan_year_sex.reset_index(), OUT, "loan_year_sex.csv")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
card_sex_unique.plot(kind="bar", ax=axes[0], title="持卡类型 × 性别（客户去重）")
axes[0].set_ylabel("客户数"); axes[0].legend(title="卡类型")
loan_year_sex.plot(kind="bar", stacked=True, ax=axes[1], title="每年新增贷款的性别分类")
axes[1].set_ylabel("贷款记录数"); axes[1].legend(title="性别")
fig.tight_layout(); save_fig(fig, OUT, "bank_relationship_charts.png")
rep.save()
print("已输出：", OUT)
