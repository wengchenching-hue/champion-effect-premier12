"""主圖：奪冠前後「Google 搜尋熱度」與「維基百科瀏覽量」兩條線，標出峰值、回到 2 倍基準、回到基線。
只讀 data/raw 已存的檔案，不重新抓。用法：python src/fig_main.py → reports/fig_main.png、reports/return_to_baseline.csv"""
import sys
from datetime import timedelta
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from decay import D0, days_back
from trends import parse

RAW = Path("data/raw")
ROSTER = pd.read_csv("reports/metrics.csv").query("article not in ['2024年世界棒球12強賽', '古林睿煬', '吳念庭']")
TRENDS_KEYWORD = "棒球"  # 搜尋熱度那條線用的關鍵字（data/raw/trends_*.csv 裡的欄名）


def latest(pattern):
    files = sorted(RAW.glob(pattern))
    return files[-1] if files else None


def to_multiple(s):
    """除以自己的基準（事件前 90～30 天中位數），兩種來源才能放在同一張圖比較。"""
    return s / s[D0 - timedelta(days=90): D0 - timedelta(days=30)].median()


# 線 1：維基百科——全隊 29 人「各自倍數」的每日中位數
wiki = pd.concat([to_multiple(pd.read_csv(latest(f"wiki_zh_{a}_2*.csv"), parse_dates=["date"], index_col="date").views)
                  for a in ROSTER.article], axis=1).median(axis=1)
lines = {"維基百科瀏覽量（12 強 29 人的中位數）": (wiki, "#14213D")}
# 基線的實際數值，讓讀者知道「1 倍」是多少
base_note = [f"維基：球員平常每天約 {ROSTER.baseline.median():.0f} 次瀏覽"
             f"（29 人中位數，最少 {ROSTER.baseline.min():.0f}、最多 {ROSTER.baseline.max():.0f} 次）"]

# 線 2：Google 搜尋熱度——最新一次手動下載的 CSV
tf = latest("trends_*_*.csv")
if tf is not None:
    tr = parse(tf.read_text(encoding="utf-8-sig"))[TRENDS_KEYWORD].asfreq("D")
    lines[f"Google 搜尋熱度（「{TRENDS_KEYWORD}」，{tf.stem.rsplit('_', 1)[1]} 下載）"] = (to_multiple(tr), "crimson")
    base_note.append(f"搜尋「{TRENDS_KEYWORD}」：平常約 {tr[D0 - timedelta(days=90): D0 - timedelta(days=30)].median():g} 點（0–100 指數）")

rows = []
plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
fig, ax = plt.subplots(figsize=(14, 7.5))
ax.axvspan(-90, -30, color="#e8e4da", zorder=0)
ax.text(-60, 0.13, "基準期（平常）\n2024-08-26\n～10-25", ha="center", fontsize=9, color="#6b6b6b")
for i, (name, (s, c)) in enumerate(lines.items()):
    peak = s[D0 - timedelta(days=14): D0 + timedelta(days=30)].idxmax()
    back2, back1 = days_back(s, peak, 2), days_back(s, peak, 1)
    rows.append({"line": name, "peak_date": peak.date(), "peak_x": round(s[peak], 1),
                 "days_back_2x": back2, "date_back_2x": (peak + timedelta(days=back2)).date() if back2 == back2 else "未回落",
                 "days_back_1x": back1, "date_back_1x": (peak + timedelta(days=back1)).date() if back1 == back1 else "未回落"})
    x = (s.index - D0).days
    ax.plot(x, s.rolling(7, center=True, min_periods=4).mean(), color=c, lw=2.6, label=name)
    px = (peak - D0).days
    ax.annotate(f"峰值 {s[peak]:,.0f} 倍\n{peak:%Y-%m-%d}（單日{'全隊中位數' if i == 0 else ''}）", (px, s.rolling(7, center=True).mean()[peak]),
                xytext=(px + 25, 300 / (3 ** i)), color=c, fontsize=10, weight="bold",
                arrowprops=dict(arrowstyle="->", color=c))
    for level, back, mk in [(2, back2, "o"), (1, back1, "s")]:
        if back != back:  # NaN：資料期間內沒降到
            continue
        bx = px + back
        ax.plot(bx, level, mk, ms=10, color=c, mec="white", mew=1.5, zorder=5)
        ax.annotate(f"第 {back} 天回到 {'2 倍' if level == 2 else '基線'}\n{peak + timedelta(days=back):%Y-%m-%d}",
                    (bx, level), xytext=(bx + 8, 4.8 * 1.6 ** i) if level == 2 else ((bx - 115, 0.42) if i == 0 else (bx + 12, 0.26)),
                    color=c, fontsize=9.5, arrowprops=dict(arrowstyle="-", color=c, lw=.8))
ax.axhline(1, color="#14213D", ls="--", lw=2)
ax.axhline(2, color="#888", ls=":", lw=1.2)
ax.text(402, 1, " 基線（1 倍）", va="center", fontsize=10, color="#14213D", weight="bold")
ax.text(105, 0.30, "基線＝1 倍＝奪冠前 90～30 天（2024-08-26～10-25）每日的中位數\n" + "\n".join(base_note),
        fontsize=9, color="#14213D", va="top", bbox=dict(fc="white", ec="#14213D", alpha=.9))
ax.text(402, 2, " 2 倍基準", va="center", fontsize=9, color="#888")
ax.axvline(0, color="crimson", lw=1.2)
ax.text(1, 900, " 2024-11-24 奪冠", color="crimson", fontsize=10, weight="bold")
ax.set_yscale("log")
ax.set_ylim(0.1, 2000)
ax.set_xlim(-95, 400)
ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
ax.set_xlabel("距奪冠日天數")
ax.set_ylabel("關注度（自己基準的倍數，7 日平均，對數軸）")
ax.grid(alpha=.3, which="both")
ax.legend(loc="upper right", fontsize=10)
if tf is None:
    ax.text(.99, .80, "Google 搜尋熱度：尚未放入 data/raw/trends_*.csv\n（下載步驟見 reports/trends_howto.md）",
            transform=ax.transAxes, ha="right", fontsize=9, color="crimson", style="italic")
ax.set_title("奪冠前後的關注度：多快退燒、多久回到基線？（● 回到 2 倍、■ 回到基線）", fontsize=14, weight="bold")
fig.text(.01, .055, "兩條線各量什麼：", fontsize=9, weight="bold")
fig.text(.01, .03, "維基百科瀏覽量＝每天實際打開條目的次數（Wikimedia 精確計數、排除機器人）；取 12 強全隊 28 名球員＋總教練各自倍數的中位數。"
         "　Google 搜尋熱度＝Google 對搜尋量抽樣後的 0–100 相對指數，每次下載可能略有不同。", fontsize=8.5)
fig.text(.01, .008, "基線＝事件前 90～30 天的中位數；回到 X 倍＝峰值後 7 日平均第一次 ≤ X 倍的天數。資料：Wikimedia Pageviews API（2026-12-14 抓取）"
         + ("、Google Trends 手動下載 CSV" if tf is not None else ""), fontsize=8, color="gray")
fig.tight_layout(rect=(0, .07, 1, 1))
fig.savefig("reports/fig_main.png", dpi=150)
pd.DataFrame(rows).to_csv("reports/return_to_baseline.csv", index=False, encoding="utf-8-sig")
print(pd.DataFrame(rows).to_string(index=False))
