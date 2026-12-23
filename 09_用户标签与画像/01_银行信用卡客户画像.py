# -*- coding: utf-8 -*-
"""第9章：用户标签体系与用户画像（银行客户信用卡画像）。
将 Power BI/Excel 的客户分群、标签加工迁移为 Python：关系建模 -> 客户级指标 -> 标签分层。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, read_csv_auto, Report, save_fig, save_table

OUT = out_dir("ch09_bank_customer_profile")
rep = Report("第9章：银行客户画像与标签加工", OUT)
D = ("第9章 用户标签体系与用户画像专题", "data")

def money(v):
    if pd.isna(v): return np.nan
    s = str(v).strip().replace(",", "").replace("$", "")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else np.nan

accounts = read_csv_auto(src(*D, "accounts.csv"))
card = read_csv_auto(src(*D, "card.csv"))
clients = read_csv_auto(src(*D, "clients.csv"))
disp = read_csv_auto(src(*D, "disp.csv"))
district = read_csv_auto(src(*D, "district.csv"))
loans = read_csv_auto(src(*D, "loans.csv"))
order = read_csv_auto(src(*D, "order.csv"))
trans = read_csv_auto(src(*D, "trans.csv"))
rep.log("原始表行数：" + str({k: len(v) for k, v in [("accounts", accounts), ("card", card), ("clients", clients), ("disp", disp), ("loans", loans), ("trans", trans), ("district", district), ("order", order)]}))
for d in [accounts, card, clients, disp, district, loans, order, trans]:
    d.columns = [str(c).strip() for c in d.columns]

# 交易金额/贷款金额转换
trans["date"] = pd.to_datetime(trans["date"], errors="coerce")
trans["amount_num"] = trans["amount"].map(money)
trans["balance_num"] = trans["balance"].map(money)
loans["date"] = pd.to_datetime(loans["date"], errors="coerce")
loans["amount"] = pd.to_numeric(loans["amount"], errors="coerce")
loans["payments"] = pd.to_numeric(loans["payments"], errors="coerce")
order["amount"] = pd.to_numeric(order["amount"], errors="coerce")
rep.log(f"交易金额字段样例：{trans['amount'].head(3).tolist()} -> 数值后非空 {trans['amount_num'].notna().sum()} / {len(trans)}")

# 账户级聚合
trans_acct = trans.groupby("account_id").agg(交易笔数=("trans_id", "size"), 交易总额=("amount_num", "sum"),
                                          平均单笔=("amount_num", "mean"), 最近交易日期=("date", "max")).reset_index()
loan_acct = loans.groupby("account_id").agg(贷款笔数=("loan_id", "size"), 贷款总额=("amount", "sum"),
                                          平均月供=("payments", "mean"), 最早贷款日期=("date", "min"), 最近贷款日期=("date", "max")).reset_index()
acct = accounts.merge(trans_acct, on="account_id", how="left").merge(loan_acct, on="account_id", how="left")
# 地区指标
district = district.rename(columns={"A1": "district_id"}).copy()
if "district_id" in district.columns:
    district["district_id"] = pd.to_numeric(district["district_id"], errors="coerce")
    if "GDP" in district.columns: district["GDP"] = pd.to_numeric(district["GDP"], errors="coerce")
    district["地区经济分位标签"] = pd.qcut(district["GDP"], q=4, labels=["低经济Q1", "中低经济Q2", "中高经济Q3", "高经济Q4"]) if "GDP" in district.columns and district["GDP"].notna().any() else "未知"

# 客户级指标：连接 disp -> clients -> accounts，card 连接到 disp
clients["birth_date"] = pd.to_datetime(clients["birth_date"], errors="coerce")
REF = pd.Timestamp("2020-01-01")
clients["年龄"] = ((REF - clients["birth_date"]).dt.days / 365.25).round(0)
clients["年龄标签"] = pd.cut(clients["年龄"], bins=[0, 25, 35, 45, 60, 120], labels=["<25", "25-35", "35-45", "45-60", "60+"], right=False)
clients = clients.merge(district[["district_id", "GDP", "地区经济分位标签"]] if "district_id" in district.columns else pd.DataFrame(columns=["district_id", "GDP", "地区经济分位标签"]),
                        on="district_id", how="left") if "district_id" in clients.columns else clients
# 账户分布聚合到 disp/client
disp_acct = disp.merge(acct, on="account_id", how="left")
client_base = disp_acct.groupby("client_id").agg(
    账户数=("account_id", "nunique"), 交易笔数=("交易笔数", "sum"), 交易总额=("交易总额", "sum"),
    贷款笔数=("贷款笔数", "sum"), 贷款总额=("贷款总额", "sum"), 账户类型数=("type", "nunique")).reset_index()
client_base = clients.merge(client_base, on="client_id", how="left").fillna({"账户数": 0, "交易笔数": 0, "交易总额": 0, "贷款笔数": 0, "贷款总额": 0})
# 卡维度：disp_id -> card, 汇总到客户
card_client = card.merge(disp[["disp_id", "client_id"]], on="disp_id", how="left")
card_sum = card_client.groupby("client_id").agg(卡数=("card_id", "nunique"), 卡类型数=("type", "nunique")).reset_index()
client_base = client_base.merge(card_sum, on="client_id", how="left").fillna({"卡数": 0, "卡类型数": 0})
# 标签：等频分位（避免阈值主观）
def quantile_label(s, q=0.25, labels=("低", "中", "高")):
    s = pd.to_numeric(s, errors="coerce")
    if s.notna().sum() == 0: return pd.Series("未知", index=s.index)
    hi = s.quantile(0.75); lo = s.quantile(0.25)
    return s.apply(lambda x: "未知" if pd.isna(x) else ("高" if x >= hi else ("低" if x <= lo else "中")))
client_base["交易活跃标签"] = quantile_label(client_base["交易笔数"])
client_base["交易金额标签"] = quantile_label(client_base["交易总额"])
client_base["贷款规模标签"] = np.where(client_base["贷款笔数"] > 0, quantile_label(client_base["贷款总额"]), "无贷款")
client_base["高价值客户标签"] = np.where((client_base["交易总额"] >= client_base["交易总额"].quantile(0.75)) & (client_base["贷款总额"] >= client_base["贷款总额"].quantile(0.75)), "高价值", "普通/其他")
# 性别、年龄、地区分布
gender = client_base.groupby("sex").agg(客户数=("client_id", "nunique"), 平均交易笔数=("交易笔数", "mean"), 平均交易总额=("交易总额", "mean"), 平均贷款总额=("贷款总额", "mean")).reset_index()
age_dist = client_base.groupby("年龄标签", observed=False).agg(客户数=("client_id", "nunique"), 平均交易笔数=("交易笔数", "mean"), 平均交易总额=("交易总额", "mean")).reset_index()
card_dist = client_base.groupby("卡数").agg(客户数=("client_id", "nunique")).reset_index()
loan_status = loans.groupby("status").agg(贷款笔数=("loan_id", "size"), 贷款总额=("amount", "sum"), 平均金额=("amount", "mean")).reset_index()
rep.log("\n【1】客户画像总览")
rep.log(f"clients={len(clients)}，唯一客户ID={clients['client_id'].nunique()}；card={len(card)}，disp={len(disp)}，accounts={len(accounts)}，loans={len(loans)}，trans={len(trans)}")
rep.log("\n【2】性别画像"); rep.table(gender.round(2))
rep.log("\n【3】年龄分群画像"); rep.table(age_dist.round(2))
rep.log("\n【4】持卡数分布"); rep.table(card_dist)
rep.log("\n【5】贷款状态分布"); rep.table(loan_status.round(2))
rep.log("\n【6】标签分群（交易活跃/金额）")
for col in ["交易活跃标签", "交易金额标签", "贷款规模标签", "高价值客户标签"]:
    rep.log(f"\n{col}："); rep.table(client_base[col].value_counts(dropna=False).rename_axis(col).reset_index(name="人数"))
# 年龄 × 性别
age_gender = client_base.groupby(["年龄标签", "sex"], observed=False).agg(客户数=("client_id", "nunique"), 平均交易总额=("交易总额", "mean")).reset_index()
save_table(client_base, OUT, "ch09_client_profile_tags.csv")
save_table(gender, OUT, "ch09_gender_profile.csv"); save_table(age_dist, OUT, "ch09_age_profile.csv")
save_table(card_dist, OUT, "ch09_card_count.csv"); save_table(loan_status, OUT, "ch09_loan_status.csv")
save_table(age_gender, OUT, "ch09_age_gender.csv")
fig, axes = plt.subplots(2, 2, figsize=(15, 10))
axes[0, 0].bar(gender["sex"].astype(str), gender["客户数"], color="#4c78a8"); axes[0, 0].set_title("客户性别分布")
axes[0, 1].bar(age_dist["年龄标签"].astype(str), age_dist["客户数"], color="#f58518"); axes[0, 1].set_title("客户年龄分布")
axes[1, 0].bar(card_dist["卡数"].astype(str), card_dist["客户数"], color="#54a24b"); axes[1, 0].set_title("客户持卡数分布")
seg = client_base["交易活跃标签"].value_counts().reindex(["高", "中", "低"]).fillna(0)
axes[1, 1].pie(seg, labels=seg.index, autopct="%1.1f%%", startangle=90, colors=["#e45756", "#72b7b2", "#bbbbbb"]); axes[1, 1].set_title("交易活跃标签分布")
fig.tight_layout(); save_fig(fig, OUT, "bank_customer_profile_dashboard.png")
rep.log("\n项目内涵：Power BI 的用户画像通常由客户维度+交易/贷款/卡片事实表聚合而来；Python 中先做关系连接与粒度控制，再构造交易活跃度、贷款规模、持卡数、年龄/地区等标签。标签阈值应是业务规则或分位数，并避免把相关性直接说成因果。")
rep.save(); print("已输出：", OUT)
