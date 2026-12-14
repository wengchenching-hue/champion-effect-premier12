"""抓球員/賽事條目的 Wikipedia 瀏覽量，輸出 reports/metrics.csv 與兩張圖。用法：python src/plot.py"""
import json, sys, time
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
from decay import D0, fetch, metrics

ARTICLES = ["2024年世界棒球12強賽", "陳傑憲", "林家正", "林昱珉", "潘傑楷", "江坤宇",
            "吳念庭", "陳晨威", "古林睿煬", "曾豪駒"]
SOURCE = f"資料來源：Wikimedia Pageviews API（zh.wikipedia，使用者流量），抓取日 {date.today()}"

plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

out = Path("reports"); out.mkdir(exist_ok=True)
raw = Path("data/raw"); raw.mkdir(parents=True, exist_ok=True)

series, rows = {}, []
for a in ARTICLES:
    s = fetch(a, "zh")
    s.rename("views").to_csv(raw / f"wiki_zh_{a}_{date.today():%Y%m%d}.csv", index_label="date")
    m = metrics(s)
    rows.append({"article": a, **m})
    if m["baseline"]:  # 基準為 0 時倍數無意義，不畫
        series[a] = s / m["baseline"]
    time.sleep(1)  # Wikimedia 對連續請求會回 429

df = pd.DataFrame(rows)
df.round(2).to_csv(out / "metrics.csv", index=False, encoding="utf-8-sig")
print(df.round(2).to_string(index=False))

# 圖 1：衰減曲線（左：D0 前後 60 天逐日；右：兩年 7 日平均）
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 7), sharey=True)
for a, x in series.items():
    days = (x.index - D0).days
    lw = 2.8 if a == ARTICLES[0] else 1.4
    near = (days >= -14) & (days <= 60)
    ax1.plot(days[near], x[near], lw=lw, label=a)
    ax2.plot(days, x.rolling(7, center=True).mean(), lw=lw, label=a)
for ax, title in [(ax1, "奪冠前後 60 天（逐日）"), (ax2, "兩年走勢（7 日移動平均）")]:
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")  # 1000 比 10³ 好讀，也避開中文字型缺負號
    ax.axhline(1, color="gray", ls="--", lw=1)
    ax.axvline(0, color="crimson", lw=1)
    ax.set_title(title)
    ax.set_xlabel("距奪冠日（2024-11-24）天數")
    ax.grid(alpha=.3, which="both")
ax1.set_ylabel("關注度（奪冠前基準的倍數，對數軸）")
ax2.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=9)
# 事件標記：與網站共用 web/events.json；相鄰編號上下錯開
events = json.loads(Path("web/events.json").read_text(encoding="utf-8"))["events"]
for i, e in enumerate(events):
    x = (pd.Timestamp(e["date"]) - D0).days
    ax2.axvline(x, color="crimson", alpha=.4, ls=":", lw=1)
    ax2.text(x, .97 - (i % 2) * .06, str(i + 1), transform=ax2.get_xaxis_transform(), ha="center", va="center",
             color="white", fontsize=8, weight="bold", bbox=dict(boxstyle="circle,pad=0.25", fc="crimson", ec="none"))
fig.text(.01, .055, "  ".join(f"{i + 1}. {e['date']} {e['label']}" for i, e in enumerate(events[:5])), fontsize=9)
fig.text(.01, .03, "  ".join(f"{i + 1}. {e['date']} {e['label']}" for i, e in enumerate(events) if i >= 5), fontsize=9)
fig.suptitle("冠軍效應有多長？12 強奪冠後 Wikipedia 條目關注度", fontsize=15, weight="bold")
fig.text(.01, .01, SOURCE + "；基準 = 奪冠前 90～30 天瀏覽量中位數", fontsize=8, color="gray")
fig.tight_layout(rect=(0, .08, 1, 1))
fig.savefig(out / "fig_decay.png", dpi=150)

# 圖 2：排行（峰值倍數 / 半衰期 / 一年後倍數）
d = df.dropna(subset=["peak_x"]).set_index("article")
fig, axes = plt.subplots(1, 3, figsize=(16, 6))
for ax, (col, title, fmt) in zip(axes, [
        ("peak_x", "峰值是基準的幾倍", "{:,.0f}×"),
        ("half_life_days", "半衰期（天，R²<0.7 不列）", "{:.1f} 天"),
        ("new_base_x", "半年～一年後仍是基準的幾倍", "{:.1f}×")]):
    v = d[col].where(d["r2"] >= 0.7) if col == "half_life_days" else d[col]
    v = v.dropna().sort_values()
    ax.barh(v.index, v.values, color="#3b6fb6")
    for i, val in enumerate(v.values):
        ax.text(val, i, " " + fmt.format(val), va="center", fontsize=9)
    ax.set_title(title)
    ax.margins(x=.25)
    if col == "new_base_x":
        ax.axvline(1, color="gray", ls="--", lw=1)
fig.suptitle("誰最紅、誰退最快、誰留下來？", fontsize=15, weight="bold")
fig.text(.01, .01, SOURCE, fontsize=8, color="gray")
fig.tight_layout(rect=(0, .03, 1, 1))
fig.savefig(out / "fig_ranking.png", dpi=150)
print("已輸出 reports/fig_decay.png、reports/fig_ranking.png、reports/metrics.csv")
