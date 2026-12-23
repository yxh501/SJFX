# -*- coding: utf-8 -*-
"""第8章：SQL 基础语法与 MySQL 入门——SQL 查询逻辑的 Python/SQLite 对照实验（补充实验）。
教材第8章既有 SQL 脚本也有数据导入教程；这里用 Python 内置 sqlite3 把同一批 CSV 查询迁移为可重复实验，
并与 pandas 的等价操作对照，不依赖本机 MySQL 服务。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlite3
import numpy as np
import pandas as pd
from cda_common import src, out_dir, Report, save_table

OUT = out_dir("ch08_sql_sqlite_demo")
rep = Report("第8章：SQL 查询逻辑的 SQLite/pandas 对照实验", OUT)
B = ("第8章 SQL语言基础与Mysql入门", "1、Windows系统下将数据导入到MySQL的三种方法", "方式1", "mysql_csv")

def read_noheader(name, columns, encoding_list=("gbk", "utf-8-sig", "utf-8")):
    last = None
    for enc in encoding_list:
        try:
            df = pd.read_csv(src(*B, name), header=None, names=columns, encoding=enc, low_memory=False)
            return df
        except Exception as e:
            last = e
    raise last

sale = read_noheader("sale.csv", ["year", "market", "sale", "profit"])
sale["year"] = pd.to_numeric(sale["year"], errors="coerce")
sale["sale"] = pd.to_numeric(sale["sale"], errors="coerce")
sale["profit"] = pd.to_numeric(sale["profit"], errors="coerce")
clients = read_noheader("Kdd99_clients.csv", ["client_id", "sex", "birth_date", "district_id"])
accounts = read_noheader("kdd99_accounts.csv", ["account_id", "district_id", "frequency", "date"])
disp = read_noheader("Kdd99_disp.csv", ["disp_id", "client_id", "account_id", "type"])
card = read_noheader("Kdd99_card.csv", ["card_id", "disp_id", "issued", "type"])
loans = read_noheader("Kdd99_loans.csv", ["loan_id", "account_id", "date", "amount", "duration", "payments", "status"])
trans = read_noheader("Kdd99_trans.csv", ["trans_id", "account_id", "date", "type", "operation", "amount", "balance", "k_symbol", "bank", "account"])
trans["date_str"] = trans["date"].astype(str).str.slice(0, 10)
trans_dec = trans[trans["date_str"].between("1998-12-01", "1998-12-31")].copy()
rep.log("源表行数：sale", len(sale), "clients", len(clients), "accounts", len(accounts), "disp", len(disp), "card", len(card), "loans", len(loans), "trans", len(trans), "；1998-12交易行数", len(trans_dec))

conn = sqlite3.connect(":memory:")
for name, df in [("sale", sale), ("clients", clients), ("accounts", accounts), ("disp", disp), ("card", card), ("loans", loans), ("kdd99_trans_1998_12", trans_dec)]:
    df.to_sql(name, conn, if_exists="replace", index=False)

def q(sql):
    return pd.read_sql_query(sql, conn)

# 1) 基础 SELECT / WHERE / ORDER BY
q1 = q("SELECT year, market, sale, profit FROM sale WHERE year = 2012 ORDER BY sale DESC")
rep.log("\n【1】2012 年各市场销售额（WHERE + ORDER BY）"); rep.table(q1)
# 2) 计算列与 CASE 重编码
q2 = q("""SELECT year, market, sale, profit, ROUND(profit * 1.0 / sale, 4) AS profit_rate,
       CASE WHEN profit * 1.0 / sale >= 0.08 THEN '高利润率' ELSE '一般利润率' END AS profit_level
       FROM sale ORDER BY year, market""")
rep.log("\n【2】表达式新列 + CASE 分层"); rep.table(q2)
# 3) 交易表按日期、贷款用途筛选，并用 CASE 模拟 MySQL WEEKDAY 编码
q3 = q("""SELECT account_id, date, bank, amount,
       CASE CAST(strftime('%w', date) AS INTEGER)
         WHEN 0 THEN '周末' WHEN 6 THEN '周末' ELSE '工作日' END AS weekday_name
       FROM kdd99_trans_1998_12
       WHERE date BETWEEN '1998-12-01' AND '1998-12-31' AND k_symbol = '房屋贷款'
       ORDER BY date, account_id LIMIT 20""")
rep.log("\n【3】单表筛选 + 日期重编码（前 20 行，k_symbol='房屋贷款'）"); rep.table(q3)
# 4) GROUP BY + HAVING
q4 = q("""SELECT date, COUNT(account_id) AS cnt_account, AVG(CAST(amount AS REAL)) AS mean_amount,
       SUM(CAST(amount AS REAL)) AS sum_amount
       FROM kdd99_trans_1998_12 GROUP BY date HAVING COUNT(account_id) > 20 ORDER BY date""")
rep.log("\n【4】按日分组汇总 + HAVING"); rep.table(q4.head(20))
# 5) 多表 LEFT JOIN：卡 -> disp -> 客户
q5 = q("""SELECT c.card_id, c.disp_id, c.issued, c.type AS card_type, cl.sex, cl.birth_date
       FROM card c LEFT JOIN disp d ON c.disp_id = d.disp_id
       LEFT JOIN clients cl ON d.client_id = cl.client_id
       ORDER BY c.card_id LIMIT 20""")
rep.log("\n【5】LEFT JOIN：卡-分配-客户（前20行）"); rep.table(q5)
# 6) 窗口函数（SQLite 3.25+ 支持；若旧版 SQLite 不支持则跳过）
try:
    q6 = q("""SELECT year, market, sale, DENSE_RANK() OVER (PARTITION BY year ORDER BY sale DESC) AS rk
              FROM sale ORDER BY year, rk""")
    rep.log("\n【6】窗口函数 DENSE_RANK（年度内销售额排名）"); rep.table(q6)
    save_table(q6, OUT, "ch08_sql_window_rank.csv")
except Exception as e:
    rep.log("\n【6】当前 SQLite 版本不支持窗口函数，已跳过：", str(e))
# 7) 子查询 + 聚合
q7 = q("""SELECT market, SUM(sale) AS total_sale, SUM(profit) AS total_profit
          FROM sale GROUP BY market ORDER BY total_sale DESC""")
rep.log("\n【7】市场汇总（GROUP BY）"); rep.table(q7)
# 8) pandas 等价对照：验证 q7 与 groupby 一致
p7 = sale.groupby("market", as_index=False)[["sale", "profit"]].sum().sort_values("sale", ascending=False).reset_index(drop=True)
rep.log("\n【8】pandas groupby 对照（结果应与 q7 相同）"); rep.table(p7)
rep.log("一致性检查（sale/profit 合计）：", np.allclose(q7[["total_sale", "total_profit"]].to_numpy(), p7[["sale", "profit"]].to_numpy()))

for name, df in [("q1_sale_2012", q1), ("q2_profit_case", q2), ("q3_trans_filter", q3), ("q4_group_having", q4),
                 ("q5_left_join", q5), ("q7_market_summary", q7), ("q1_pandas_compare", p7)]:
    save_table(df, OUT, name + ".csv")
rep.log("\n项目内涵：SQL 是把“取列/过滤/排序/分组/连接/子查询/窗口”写成声明式查询；pandas 是把同一流程写成 DataFrame 方法链。实际分析中 SQL 负责数据库内计算，Python 负责读取、进一步清洗、模型和展示；SQLite 适合本地复现，但方言差异（如 MySQL WEEKDAY 与 SQLite strftime）需要在迁移时显式转换。")
rep.save(); print("已输出：", OUT)
