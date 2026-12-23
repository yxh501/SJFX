# -*- coding: utf-8 -*-
"""第10章：使用效应分解方法做预报（AirPassengers 与信用卡消费额）。
Power BI/WPS 时间序列功能迁移为 Python：趋势-季节分解、季节指数、趋势外推和回测评估。
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from cda_common import src, out_dir, Report, save_fig, save_table

OUT = out_dir("ch10_effect_decomposition_forecast")
rep = Report("第10章：效应分解与时间序列预测", OUT)

# ===================== 1 AirPassengers 月度序列 =====================
rep.log("\n==================== A. AirPassengers 月度乘客数 ====================")
ap = pd.read_csv(src("第10章 使用效应分解方法做预报", "AirPassengers.csv"), encoding="utf-8-sig")
ap.columns = [c.strip() for c in ap.columns]
ap["DATE"] = pd.to_datetime(ap["DATE"], format="%m/%d/%Y", errors="coerce")
ap["AIR"] = pd.to_numeric(ap["AIR"], errors="coerce")
ap = ap.sort_values("DATE").reset_index(drop=True)
rep.log(f"AirPassengers: {len(ap)} 行，{ap['DATE'].min():%Y-%m} ~ {ap['DATE'].max():%Y-%m}")
rep.log(ap.head(3)); rep.log(ap.tail(3))

def decompose_multiplicative(series, period=12):
    s = pd.Series(series, dtype=float).reset_index(drop=True)
    # 居中移动平均：偶数周期做2期平均，避免趋势与季节混在一起
    o = (period - 1) // 2
    if period % 2 == 0:
        ma = s.rolling(period, center=True).mean()
    else:
        ma = s.rolling(period, center=True).mean()
    ratio = s / ma
    # 每个周期的季节指数=同月比例均值，再归一化到均值1
    season = ratio.groupby(np.arange(len(s)) % period).mean()
    season = season / season.mean()
    season.index = range(1, period + 1)
    season_map = pd.Series(season.values, index=season.index)
    # 提取趋势（对数线性回归，乘法模型等价于对数加法模型）
    log_s = np.log(s)
    t = np.arange(len(s), dtype=float)
    coef = np.polyfit(t, log_s, 1)
    trend = np.exp(np.polyval(coef, t))
    seasonal = t.copy()
    seasonal = season_map.values[(np.arange(len(s)) % period)] * trend
    residual = s / (trend * season_map.values[(np.arange(len(s)) % period)])
    return pd.DataFrame({"日期": ap["DATE"] if len(ap) == len(s) else np.arange(len(s)),
                         "实际值": s, "中心移动平均趋势": ma, "季节指数": season_map.values[(np.arange(len(s)) % period)],
                         "拟合趋势": trend, "乘法拟合": seasonal, "残差因子": residual}), season, coef, ma

def forecast_mult(series, dates, period=12, steps=12):
    s = pd.Series(series, dtype=float).reset_index(drop=True)
    # 在训练集上估计趋势+季节指数
    o = s.rolling(period, center=True).mean()
    ratio = s / o
    season = ratio.groupby(np.arange(len(s)) % period).mean()
    season = season / season.mean()
    t = np.arange(len(s), dtype=float)
    coef = np.polyfit(t, np.log(s), 1)
    future_t = np.arange(len(s), len(s) + steps, dtype=float)
    future_idx = (np.arange(len(s), len(s) + steps) % period)
    pred = np.exp(np.polyval(coef, future_t)) * season.values[future_idx]
    last_date = pd.to_datetime(dates.iloc[-1])
    future_dates = pd.date_range(last_date + pd.offsets.MonthBegin(1), periods=steps, freq="MS")
    return pd.DataFrame({"日期": future_dates, "预测值": pred, "趋势": np.exp(np.polyval(coef, future_t)),
                         "季节指数": season.values[future_idx]})

# 全样本分解 + 最后12个月回测
decomp, season_idx, coef, ma = decompose_multiplicative(ap["AIR"])
decomp["日期"] = ap["DATE"]
fit_eval = decomp.dropna(subset=["中心移动平均趋势"]).copy()
season_mape = np.mean(np.abs(fit_eval["残差因子"] - 1)) * 100
rep.log(f"\n季节指数（1-12月）：{season_idx.round(4).to_dict()}")
rep.log(f"对数趋势斜率={coef[0]:.5f}，截距={coef[1]:.5f}；分解样本残差因子与1的平均绝对偏差={season_mape:.2f}%")

train = ap.iloc[:-12].reset_index(drop=True); test = ap.iloc[-12:].reset_index(drop=True)
backtest = forecast_mult(train["AIR"], train["DATE"], steps=12)
test["预测值"] = backtest["预测值"].values
mae = np.mean(np.abs(test["AIR"] - test["预测值"]))
rmse = np.sqrt(np.mean((test["AIR"] - test["预测值"]) ** 2))
mape = np.mean(np.abs((test["AIR"] - test["预测值"]) / test["AIR"])) * 100
rep.log(f"\n回测（前{train.shape[0]}月训练，最后12月验证）：MAE={mae:.2f}，RMSE={rmse:.2f}，MAPE={mape:.2f}%")
rep.log(test[["DATE", "AIR", "预测值"]].round(2).to_string(index=False))
full_forecast = forecast_mult(ap["AIR"], ap["DATE"], steps=12)
rep.log("\n未来12个月预测："); rep.log(full_forecast.assign(日期=full_forecast["日期"].dt.strftime("%Y-%m")).round(2).to_string(index=False))

decomp_out = decomp.copy(); decomp_out["日期"] = decomp_out["日期"].dt.strftime("%Y-%m")
save_table(decomp_out, OUT, "airpassengers_decomposition.csv")
save_table(test[["DATE", "AIR", "预测值"]].assign(绝对误差=lambda d: (d["AIR"] - d["预测值"]).abs()), OUT, "airpassengers_backtest.csv")
save_table(full_forecast.assign(日期=full_forecast["日期"].dt.strftime("%Y-%m")), OUT, "airpassengers_forecast_12m.csv")

fig, axes = plt.subplots(2, 2, figsize=(16, 10))
axes[0, 0].plot(decomp["日期"], decomp["实际值"], label="实际", color="#4c78a8")
axes[0, 0].plot(decomp["日期"], decomp["中心移动平均趋势"], label="中心移动平均", color="#f58518")
axes[0, 0].set_title("AirPassengers 原始序列与趋势"); axes[0, 0].legend()
axes[0, 1].bar(season_idx.index, season_idx.values, color="#54a24b")
axes[0, 1].axhline(1, color="red", linestyle="--", linewidth=1); axes[0, 1].set_title("月度季节指数")
axes[1, 0].plot(ap["DATE"], decomp["拟合趋势"], label="趋势成分", color="#e45756")
axes[1, 0].plot(ap["DATE"], decomp["残差因子"], label="残差因子", color="#72b7b2", alpha=0.7)
axes[1, 0].set_title("分解成分"); axes[1, 0].legend()
axes[1, 1].plot(ap["DATE"], ap["AIR"], label="历史", color="#4c78a8")
axes[1, 1].plot(full_forecast["日期"], full_forecast["预测值"], label="预测", marker="o", color="#f58518")
axes[1, 1].set_title("未来12个月预测"); axes[1, 1].legend()
fig.tight_layout(); save_fig(fig, OUT, "airpassengers_decomposition_forecast.png")

# ===================== 2 信用卡消费额：含节日 vs 去节日 =====================
rep.log("\n==================== B. 信用卡消费额：节日效应 ====================")
pos = pd.read_excel(src("第10章 使用效应分解方法做预报", "信用卡消费额_含节日.xlsx"), sheet_name="pos")
pos.columns = [c.strip() for c in pos.columns]
dehol = pd.read_excel(src("第10章 使用效应分解方法做预报", "信用卡消费额_去除节日.xlsx"), sheet_name="Sheet1")
dehol.columns = [c.strip() for c in dehol.columns]
# 对齐日期并统一为“万元”口径：含节日文件原值像元，去节日约百万元，去掉节假日效应后统一比较
pos["date"] = pd.to_datetime(pos["date"], errors="coerce")
dehol["日期"] = pd.to_datetime(dehol["日期"], errors="coerce")
pos["amount"] = pd.to_numeric(pos["amount"], errors="coerce")
dehol["信用卡消费额"] = pd.to_numeric(dehol["信用卡消费额"], errors="coerce")
pos = pos.sort_values("date").reset_index(drop=True); dehol = dehol.sort_values("日期").reset_index(drop=True)
rep.log(f"含节日数据 {len(pos)} 行，{pos['date'].min():%Y-%m-%d}~{pos['date'].max():%Y-%m-%d}；合计={pos['amount'].sum():,.0f}，日均={pos['amount'].mean():,.0f}")
rep.log(f"去除节日数据 {len(dehol)} 行，{dehol['日期'].min():%Y-%m-%d}~{dehol['日期'].max():%Y-%m-%d}；合计={dehol['信用卡消费额'].sum():,.2f}，日均={dehol['信用卡消费额'].mean():,.2f}")
# 量纲检查：含节日/10000 与去节日的量级对比
cmp = pd.DataFrame({"日期": pos["date"], "含节日原值": pos["amount"], "含节日_万元": pos["amount"] / 10000,
                    "去节日_万元": dehol["信用卡消费额"]})
cmp["节日效应_万元"] = cmp["含节日_万元"] - cmp["去节日_万元"]
if len(cmp):
    cmp["节日效应率"] = np.where(cmp["去节日_万元"] != 0, cmp["节日效应_万元"] / cmp["去节日_万元"], np.nan)
rep.log("\n节日效应最大的前10天（含节日 - 去节日）：")
rep.table(cmp.sort_values("节日效应_万元", ascending=False).head(10).round(3))
rep.log("\n按周/节假日高峰说明：峰值日期=" + ", ".join(cmp.sort_values("节日效应_万元", ascending=False).head(5)["日期"].dt.strftime("%Y-%m-%d").tolist()))
save_table(cmp.assign(日期=cmp["日期"].dt.strftime("%Y-%m-%d")), OUT, "credit_card_holiday_effect.csv")

fig, axes = plt.subplots(1, 2, figsize=(15, 5.5))
axes[0].plot(cmp["日期"], cmp["含节日_万元"], marker="o", label="含节日(万元)", color="#4c78a8")
axes[0].plot(cmp["日期"], cmp["去节日_万元"], marker="o", label="去节日(万元)", color="#f58518")
axes[0].set_title("信用卡消费额：含节日 vs 去节日"); axes[0].tick_params(axis="x", rotation=45); axes[0].legend()
axes[1].bar(cmp["日期"].dt.day, cmp["节日效应_万元"], color=np.where(cmp["节日效应_万元"] >= 0, "#54a24b", "#e45756"))
axes[1].set_title("按日期的节日效应（万元）"); axes[1].set_xlabel("3月日期")
fig.tight_layout(); save_fig(fig, OUT, "credit_card_holiday_effect.png")
rep.log("\n项目内涵：效应分解=把观测序列拆成趋势(T)、季节/节日(S)、随机(I)。AirPassengers 用乘法分解（量级随趋势增长，季节效应按比例放大）；信用卡消费额直接对比去节日前后差异，估算节日效应。预测时只用训练期估计季节指数与趋势，再用留出期回测避免“用未来数据预测过去”。")
rep.save(); print("已输出：", OUT)
