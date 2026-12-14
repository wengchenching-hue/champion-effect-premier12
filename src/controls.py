"""對照事件：同一套指標比較不同棒球國際賽的退燒速度。用法：python src/controls.py
輸出 reports/controls.csv、reports/fig_controls.png；選擇理由見 reports/controls.md"""
import sys, time
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
from decay import fetch, metrics

# 國家隊條目改過名，瀏覽量記在當時的標題下：用「|」列出的標題逐日加總
TEAM_ZH = "中華成棒隊|中華民國棒球代表隊|中華台北棒球代表隊"
# (圖例名稱, 語言, 條目, 事件日, 頁面類型)
CONTROLS = [
    ("2024 12 強・中華隊奪冠（主事件）", "zh", "2024年世界棒球12強賽", "2024-11-24", "賽事"),
    ("2024 12 強・中華隊奪冠（主事件）", "zh", TEAM_ZH, "2024-11-24", "國家隊"),
    ("2023 WBC・台中主辦、中華隊預賽出局", "zh", "2023年世界棒球經典賽", "2023-03-12", "賽事"),
    ("2023 WBC・台中主辦、中華隊預賽出局", "zh", TEAM_ZH, "2023-03-12", "國家隊"),
    ("2023 WBC・日本奪冠（日文維基）", "ja", "2023 ワールド・ベースボール・クラシック", "2023-03-22", "賽事"),
    ("2023 WBC・日本奪冠（日文維基）", "ja", "野球日本代表", "2023-03-22", "國家隊"),
    ("2024 12 強・日本決賽落敗（日文維基）", "ja", "2024 WBSCプレミア12", "2024-11-24", "賽事"),
    ("2024 12 強・日本決賽落敗（日文維基）", "ja", "野球日本代表", "2024-11-24", "國家隊"),
]
COLORS = ["crimson", "#7f7f7f", "#1f4e9c", "#e69f00"]

plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
raw, out = Path("data/raw"), Path("reports")
raw.mkdir(parents=True, exist_ok=True)

rows, series = [], {}
for name, lang, art, d0, kind in CONTROLS:
    d0 = pd.Timestamp(d0)
    s = pd.concat([fetch(a, lang, d0) for a in art.split("|")], axis=1).fillna(0).sum(axis=1)  # 各標題起始日不同，缺的日子補 0
    s.rename("views").to_csv(raw / f"wiki_{lang}_{art.split('|')[0]}_D0-{d0:%Y%m%d}_{date.today():%Y%m%d}.csv", index_label="date")
    m = metrics(s, d0)
    rows.append({"event": name, "page": kind, "lang": lang, "article": art, "d0": d0.date(), **m})
    series[(name, kind)] = pd.Series((s / m["baseline"]).values, index=(s.index - d0).days)
    time.sleep(1)  # 放慢請求，減少被限流

df = pd.DataFrame(rows)
df.round(2).to_csv(out / "controls.csv", index=False, encoding="utf-8-sig")
print(df[["event", "page", "baseline", "peak_date", "peak_x", "half_life_days", "r2", "days_back_2x", "month_x", "new_base_x"]]
      .round(2).to_string(index=False))

names = list(dict.fromkeys(r[0] for r in CONTROLS))
fig, axes = plt.subplots(1, 2, figsize=(15, 6.5), sharey=True)
for ax, kind in zip(axes, ["賽事", "國家隊"]):
    for name, c in zip(names, COLORS):
        x = series[(name, kind)].rolling(7, center=True).mean().loc[-30:180]
        ax.plot(x.index, x.values, color=c, lw=2.6 if c == "crimson" else 1.6, label=name)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
    ax.axhline(1, color="gray", ls="--", lw=1)
    ax.axhline(2, color="gray", ls=":", lw=1)
    ax.axvline(0, color="black", lw=1)
    ax.set_title(f"{kind}頁面", fontsize=13)
    ax.set_xlabel("距事件日天數")
    ax.grid(alpha=.3, which="both")
axes[0].set_ylabel("關注度（事件前基準的倍數，7 日平均，對數軸）")
axes[1].legend(loc="upper right", fontsize=9)
fig.suptitle("對照事件：哪一次的熱度退得最慢？（虛線 = 基準、點線 = 2 倍基準）", fontsize=15, weight="bold")
fig.text(.01, .01, f"資料來源：Wikimedia Pageviews API（zh / ja.wikipedia，使用者流量），抓取日 {date.today()}；"
         "基準 = 各事件日前 90～30 天中位數", fontsize=8, color="gray")
fig.tight_layout(rect=(0, .03, 1, 1))
fig.savefig(out / "fig_controls.png", dpi=150)
print("已輸出 reports/controls.csv、reports/fig_controls.png")
