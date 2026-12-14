"""主問題 1 的比較圖：奪冠前後「Google 搜尋熱度」與「台灣棒球相關維基瀏覽量」兩條曲線，用實際日期。
只讀 data/raw 已存的檔案。用法：python src/fig_compare.py → reports/fig_compare.png、reports/compare.csv"""
import sys
from datetime import timedelta
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from decay import D0, days_back
from trends import parse

B0, B1 = D0 - timedelta(days=90), D0 - timedelta(days=30)
RAW = Path("data/raw")
ROSTER = pd.read_csv("reports/metrics.csv").query("article not in ['2024年世界棒球12強賽', '古林睿煬', '吳念庭']")
latest = lambda pattern: (sorted(RAW.glob(pattern)) or [None])[-1]
to_multiple = lambda s: s / s[B0:B1].median()
read = lambda f: pd.read_csv(f, parse_dates=["date"], index_col="date").views

# 維基：12 強賽事條目＋中華成棒隊條目＋全隊 29 人，每天的瀏覽量加總
files = [latest("wiki_zh_2024年世界棒球12強賽_D0-20241124_*.csv"), latest("wiki_zh_中華成棒隊_D0-20241124_*.csv")] \
    + [latest(f"wiki_zh_{a}_2*.csv") for a in ROSTER.article]
wiki_raw = pd.concat([read(f) for f in files], axis=1).fillna(0).sum(axis=1)

tf = latest("trends_*_*.csv")
if tf is None:
    sys.exit("沒有 data/raw/trends_*.csv：請先依 reports/trends_howto.md 下載 Google Trends")
search_raw = parse(tf.read_text(encoding="utf-8-sig"))["棒球"].asfreq("D")
end = search_raw.index[-1]
wiki_raw = wiki_raw[:end]

lines = [  # (名稱, 原始序列, 顏色, 基線說明)
    ("Google 搜尋熱度：搜尋「棒球」（台灣）", search_raw, "crimson", "平常約 {:g} 點，0–100 指數"),
    (f"維基百科瀏覽量：台灣棒球相關 {len(files)} 個條目合計", wiki_raw, "#14213D", "平常每天約 {:,.0f} 次"),
]

plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
fig, ax = plt.subplots(figsize=(14, 7.2))
ax.axvspan(B0, B1, color="#e8e4da", zorder=0)
ax.text(B0 + (B1 - B0) / 2, 0.14, f"基準期（平常）\n{B0:%Y-%m-%d}～{B1:%m-%d}", ha="center", fontsize=9, color="#6b6b6b")
rows = []
for i, (name, raw, c, base_fmt) in enumerate(lines):
    s = to_multiple(raw)
    peak = s[D0 - timedelta(days=14): D0 + timedelta(days=30)].idxmax()
    b2, b1 = days_back(s, peak, 2), days_back(s, peak, 1)
    late = s[D0 + timedelta(days=120): end].median()
    rows.append({"line": name, "baseline_raw": raw[B0:B1].median(), "peak_date": peak.date(), "peak_x": round(s[peak], 1),
                 "days_back_2x": b2, "days_back_1x": b1, "median_x_day120_to_end": round(late, 2)})
    ax.plot(s.index, s, color=c, lw=.8, alpha=.35)
    ax.plot(s.index, s.rolling(7, center=True, min_periods=4).mean(), color=c, lw=2.6,
            label=f"{name}（{base_fmt.format(raw[B0:B1].median())}）")
    ax.annotate(f"單日峰值 {s[peak]:,.0f} 倍", (peak, s[peak]), xytext=(peak + timedelta(days=12), s[peak] * (1.3 if i else 0.75)),
                color=c, fontsize=11, weight="bold", arrowprops=dict(arrowstyle="->", color=c))
    for level, back, mk, word in [(2, b2, "o", "2 倍"), (1, b1, "s", "基線")]:
        if back != back:
            continue
        d = peak + timedelta(days=back)
        ax.plot(d, level, mk, ms=10, color=c, mec="white", mew=1.5, zorder=5)
        ax.annotate(f"第 {back} 天回到{word}（{d:%m-%d}）", (d, level), color=c, fontsize=9.5,
                    xytext=(d + timedelta(days=6), level * 3.2) if i else (d + timedelta(days=25), 0.21 if level == 2 else 0.145),
                    arrowprops=dict(arrowstyle="-", color=c, lw=.8))

for d, label in [("2024-11-13", "12 強首戰勝韓國"), ("2025-02-21", "經典賽資格賽（2/21～25）")]:
    ax.axvline(pd.Timestamp(d), color="#888", ls=":", lw=1)
    ax.text(pd.Timestamp(d), 0.11, f"{label} ", fontsize=9, color="#555", rotation=90, va="bottom", ha="right")
ax.axvline(D0, color="crimson", lw=1.2)
ax.text(D0, 1300, f" {D0:%Y-%m-%d} 奪冠", color="crimson", fontsize=10, weight="bold", va="top")
ax.axhline(1, color="#14213D", ls="--", lw=2)
ax.axhline(2, color="#888", ls=":", lw=1.2)
ax.text(1.002, 1, "基線（1 倍）", transform=ax.get_yaxis_transform(), va="center", fontsize=10, color="#14213D", weight="bold")
ax.text(1.002, 2, "2 倍", transform=ax.get_yaxis_transform(), va="center", fontsize=9, color="#888")
ax.set_yscale("log")
ax.set_ylim(0.1, 1500)
ax.set_xlim(B0 - timedelta(days=3), end)
ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
ax.xaxis.set_major_locator(mdates.MonthLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
ax.set_ylabel("關注度（各自基線的倍數，對數軸）")
ax.grid(alpha=.3, which="both")
ax.legend(loc="upper right", fontsize=10)
ax.set_title("奪冠前後：Google 搜尋熱度 vs 維基百科瀏覽量（粗線 7 日平均、細線每日；● 回到 2 倍、■ 回到基線）", fontsize=13, weight="bold")
fig.text(.01, .03, f"維基條目：2024 年世界棒球 12 強賽、中華成棒隊、12 強全隊 28 名球員＋總教練，每日瀏覽量加總（Wikimedia Pageviews，排除機器人，2026-12-14 抓取）。"
         f"\nGoogle 搜尋熱度：Google Trends 手動下載（{tf.stem.rsplit('_', 1)[1]}），台灣，0–100 相對指數。基線＝{B0:%Y-%m-%d}～{B1:%m-%d} 每日中位數；兩條線各除以自己的基線才放在同一張圖。",
         fontsize=8.5, color="gray")
fig.tight_layout(rect=(0, .06, .97, 1))
fig.savefig("reports/fig_compare.png", dpi=150)
pd.DataFrame(rows).to_csv("reports/compare.csv", index=False, encoding="utf-8-sig")
print(pd.DataFrame(rows).to_string(index=False))
