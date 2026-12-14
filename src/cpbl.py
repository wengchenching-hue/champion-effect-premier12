"""子問題：2025 中職觀眾有沒有上升？能不能歸因於冠軍效應？
用法：python src/fetch_cpbl_games.py（先抓逐場資料）→ python src/cpbl.py
輸出：reports/fig_cpbl.png、reports/cpbl_stadium.csv、reports/cpbl_model.csv"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
from decay import fetch

DOME = "台北大巨蛋"
league = pd.read_csv("data/raw/cpbl_attendance_20261214.csv").set_index("year")  # 官網年度總數
g = pd.concat([pd.read_csv(f"data/raw/cpbl_games_{y}_20261214.csv", parse_dates=["date"]).assign(year=y)
               for y in (2023, 2024, 2025)])
g["weekend"] = (g.date.dt.day_of_week >= 5).astype(int)
g["month"] = g.date.dt.month.clip(4, 10)  # 3 月只有開幕戰幾場，併入 4 月


def fe_model(d):
    """log(人數) ~ 年度 + 球場 + 月份 + 週末（固定效果，最小平方法）。回傳各年相對 2023 的成長與 95% 信賴區間。"""
    X = pd.get_dummies(d[["stadium"]].assign(year=d.year.astype(str), month=d.month.astype(str)), drop_first=True)
    X = X.astype(float).assign(weekend=d.weekend.values)
    X.insert(0, "const", 1.0)
    y = np.log(d.attendance.clip(lower=1)).values
    b, *_ = np.linalg.lstsq(X.values, y, rcond=None)
    s2 = ((y - X.values @ b) ** 2).sum() / (len(y) - X.shape[1])
    V = pd.DataFrame(s2 * np.linalg.inv(X.values.T @ X.values), X.columns, X.columns)
    b = pd.Series(b, X.columns)
    out = {}
    for name, coef, var in [("2024 vs 2023", b.year_2024, V.loc["year_2024", "year_2024"]),
                            ("2025 vs 2024", b.year_2025 - b.year_2024,
                             V.loc["year_2025", "year_2025"] + V.loc["year_2024", "year_2024"] - 2 * V.loc["year_2025", "year_2024"]),
                            ("週末 vs 平日", b.weekend, V.loc["weekend", "weekend"])]:
        se = np.sqrt(var)
        out[name] = {"成長": np.exp(coef) - 1, "下限95": np.exp(coef - 1.96 * se) - 1, "上限95": np.exp(coef + 1.96 * se) - 1}
    return pd.DataFrame(out).T, len(d)


def _selftest():
    rng = np.random.default_rng(0)
    d = pd.DataFrame({"stadium": rng.choice(["A", "B", "C"], 900), "year": np.repeat([2023, 2024, 2025], 300),
                      "month": rng.integers(4, 11, 900), "weekend": rng.integers(0, 2, 900)})
    d["attendance"] = np.exp(8 + d.stadium.map({"A": 0, "B": .3, "C": -.2}) + .1 * (d.year == 2024)
                             + .4 * (d.year == 2025) + .35 * d.weekend + rng.normal(0, .05, 900))
    m, _ = fe_model(d)
    assert abs(m.loc["2025 vs 2024", "成長"] - (np.exp(.3) - 1)) < .02, m


_selftest()
nd = g[g.stadium != DOME]
model, n = fe_model(nd)
model.round(3).to_csv("reports/cpbl_model.csv", encoding="utf-8-sig")
print(f"非大巨蛋 {n} 場，控制球場、月份、週末後的成長：\n{model.round(3).to_string()}")

stadium = g.pivot_table(index="stadium", columns="year", values="attendance", aggfunc=["count", "mean"]).round(0)
stadium.to_csv("reports/cpbl_stadium.csv", encoding="utf-8-sig")
main = [s for s in ["洲際", "台南", "天母", "新莊", "樂天桃園", "澄清湖"] if stadium[("count", 2023)].get(s, 0) >= 9]
monthly = nd.pivot_table(index="month", columns="year", values="attendance", aggfunc="mean")
yoy = pd.DataFrame({"2024 比 2023": monthly[2024] / monthly[2023] - 1, "2025 比 2024": monthly[2025] / monthly[2024] - 1})
print("\n非大巨蛋，每月平均每場的年增率：\n" + yoy.round(3).to_string())

# 關注度外溢：中職維基條目，例行賽期間（4–10 月）每日瀏覽量中位數
wiki = pd.concat([fetch("中華職業棒球大聯盟", "zh", pd.Timestamp(d)) for d in ("2023-07-05", "2025-06-01")])
wiki = wiki[~wiki.index.duplicated()].sort_index()
season = wiki[wiki.index.month.isin(range(4, 11))]
wiki_year = season.groupby(season.index.year).median().loc[2023:2025]
print("\n中職維基條目，例行賽期間每日瀏覽量中位數：", wiki_year.to_dict())

plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
fig, axes = plt.subplots(2, 2, figsize=(15, 10))
YC = {2023: "#b8bec8", 2024: "#3b6fb6", 2025: "crimson"}

ax = axes[0, 0]
avg = league.avg_attendance.loc[2018:]
ax.bar(avg.index, avg, color=["#dcdfe5"] * 5 + [YC[2023], YC[2024], YC[2025]])
for y, v in avg.items():
    ax.text(y, v, f"{v:,}", ha="center", va="bottom", fontsize=9)
ax.axvline(2024.5, color="crimson", ls=":", lw=1)
# 基線＝奪冠前最後一個球季（2024）
ax.axhline(avg[2024], color="#14213D", ls="--", lw=2)
ax.text(2017.6, avg[2024] + 250, f"基線：奪冠前球季 2024＝{avg[2024]:,} 人／場", color="#14213D", fontsize=10, weight="bold")
ax.text(2025, avg[2025] * .5, f"比基線\n{avg[2025] / avg[2024] - 1:+.0%}", ha="center", color="white", fontsize=11, weight="bold")
ax.set_title("① 全聯盟平均每場觀眾（官網）：2025 首度破萬", loc="left", fontsize=12, weight="bold")
ax.set_xticks(avg.index)

ax = axes[0, 1]
w = .27
for k, y in enumerate((2023, 2024, 2025)):
    vals = [stadium[("mean", y)].get(s, np.nan) for s in main + [DOME]]
    ax.bar(np.arange(len(vals)) + (k - 1) * w, vals, w, color=YC[y], label="2024（奪冠前＝基線）" if y == 2024 else str(y))
    if y == 2025:  # 每座球場標出相對基線（2024）的變化
        for j, (v, b) in enumerate(zip(vals, [stadium[("mean", 2024)].get(s, np.nan) for s in main + [DOME]])):
            ax.text(j + w, v, f"{v / b - 1:+.0%}", ha="center", va="bottom", fontsize=9, color="crimson", weight="bold")
ax.set_xticks(range(len(main) + 1), main + ["大巨蛋\n（2024 啟用）"])
ax.legend(fontsize=9)
ax.set_title("② 各球場平均每場：2024 原有球場多半持平，2025 全面上升", loc="left", fontsize=12, weight="bold")

ax = axes[1, 0]
for col, c in zip(yoy.columns, [YC[2024], YC[2025]]):
    ax.plot(yoy.index, yoy[col] * 100, "o-", color=c, lw=2, label=col)
ax.axhline(0, color="#14213D", ls="--", lw=2)
ax.text(8.5, -2, "基線＝前一年同月（0%）", ha="center", va="top", color="#14213D", fontsize=9.5, weight="bold")
ax.set_xticks(range(4, 11), [f"{m} 月" for m in range(4, 11)])
ax.set_ylabel("年增率（%）")
ax.legend(fontsize=9)
ax.set_title("③ 非大巨蛋每月年增率：2025 整季都高，沒有逐月退燒", loc="left", fontsize=12, weight="bold")

ax = axes[1, 1]
r = model.loc[["2024 vs 2023", "2025 vs 2024"]] * 100
ax.barh(r.index, r["成長"], color=[YC[2024], YC[2025]],
        xerr=[r["成長"] - r["下限95"], r["上限95"] - r["成長"]], capsize=6)
for i, (k, v) in enumerate(r["成長"].items()):
    ax.text(v + 6, i, f"{v:+.0f}%（95% 區間 {r.loc[k, '下限95']:+.0f}～{r.loc[k, '上限95']:+.0f}%）", va="center", fontsize=10)
ax.set_xlim(-5, 80)
ax.axvline(0, color="#14213D", ls="--", lw=2)
ax.text(1, .5, "← 基線（前一年＝0%）", va="center", color="#14213D", fontsize=9.5, weight="bold")
ax.invert_yaxis()
ax.set_xlabel("平均每場成長（%）")
ax.set_title("④ 控制球場、月份、週末後（排除大巨蛋）", loc="left", fontsize=12, weight="bold")
ax.text(.98, .5, f"參考：中職維基條目瀏覽量\n（4–10 月每日中位數）\n2023：{wiki_year[2023]:,.0f} 次\n"
        f"2024：{wiki_year[2024]:,.0f} 次（{wiki_year[2024] / wiki_year[2023] - 1:+.0%}）\n"
        f"2025：{wiki_year[2025]:,.0f} 次（{wiki_year[2025] / wiki_year[2024] - 1:+.0%}）",
        transform=ax.transAxes, ha="right", va="center", fontsize=9.5, color="#333",
        bbox=dict(fc="#f6f4ef", ec="#cfc8b8"))

fig.suptitle("2025 中職觀眾有沒有跟著冠軍熱上升？", fontsize=16, weight="bold")
fig.text(.01, .012, f"資料：中華職棒官網「球迷成長數」；逐場人數 zxc22.idv.tw（整理自官方成績，三季總數與官網完全一致）；"
         f"中職維基條目瀏覽量 Wikimedia Pageviews API。抓取日 2026-12-14。非大巨蛋 {n} 場。", fontsize=8, color="gray")
fig.tight_layout(rect=(0, .025, 1, .97))
fig.savefig("reports/fig_cpbl.png", dpi=150)
print("已輸出 reports/fig_cpbl.png、cpbl_stadium.csv、cpbl_model.csv")
