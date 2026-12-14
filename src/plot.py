"""抓球員/賽事條目的 Wikipedia 瀏覽量，輸出 reports/metrics.csv 與兩張圖。用法：python src/plot.py"""
import json, sys, time
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
from decay import D0, fetch, metrics

EVENT = "2024年世界棒球12強賽"
# 正選 28 人，依「2024年世界棒球12強賽中華台北代表隊」維基頁面（投 13、捕 3、內 7、外 5），加總教練
ROSTER = ["江國豪", "陳冠宇", "林凱威", "張奕 (棒球運動員)", "陳柏清", "吳俊偉", "黃恩賜 (1996年)", "林昱珉",
          "陳冠偉", "王志煊", "黃子鵬", "莊昕諺", "郭俊麟", "吉力吉撈·鞏冠", "林家正", "戴培峰", "張政禹", "李凱威",
          "潘傑楷", "岳東華", "林立 (棒球員)", "朱育賢", "江坤宇", "邱智呈", "陳傑憲", "曾頌恩", "林安可", "陳晨威", "曾豪駒"]
OTHERS = {"古林睿煬": "古林睿煬（退出名單）", "吳念庭": "吳念庭（未入選）"}  # 不在 12 強名單，留作對照
ARTICLES = [EVENT, *ROSTER, *OTHERS]
LABEL = {a: OTHERS.get(a, a.split(" (")[0]) for a in ARTICLES}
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
    rows.append({"article": a, "label": LABEL[a], **m})
    if m["baseline"]:  # 基準為 0 時倍數無意義，不畫
        series[a] = s / m["baseline"]
    time.sleep(1)  # 放慢請求，減少被 Wikimedia 限流（429）

df = pd.DataFrame(rows)
df.round(2).to_csv(out / "metrics.csv", index=False, encoding="utf-8-sig")
print(df.round(2).to_string(index=False))

# 圖 1：衰減曲線（左：D0 前後 60 天逐日；右：兩年 7 日平均）
# 30 條線疊在一起看不清楚：全部球員畫灰色細線，只把「球員中位數」「賽事條目」和一年後最持久的 3 人上色
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 10), sharey=True)
players = [a for a in ROSTER if a in series]
top3 = df[df.article.isin(players)].nlargest(3, "new_base_x").article.tolist()
lines = {f"球員中位數（{len(players)} 人）": (pd.concat([series[a] for a in players], axis=1).median(axis=1), "black", 3),
         "12 強賽（賽事頁面）": (series[EVENT], "#1f77b4", 2.4),
         **{LABEL[a]: (series[a], c, 1.8) for a, c in zip(top3, ["#2ca02c", "#ff7f0e", "#d62728"])}}
for a in players:
    x, days = series[a], (series[a].index - D0).days
    near = (days >= -14) & (days <= 60)
    ax1.plot(days[near], x[near], color="#b8bec8", lw=.8, alpha=.7)
    ax2.plot(days, x.rolling(7, center=True).mean(), color="#b8bec8", lw=.8, alpha=.7)
for name, (x, c, lw) in lines.items():
    days = x.index.map(lambda d: (d - D0).days)
    near = (days >= -14) & (days <= 60)
    ax1.plot(days[near], x[near], color=c, lw=lw, label=name)
    ax2.plot(days, x.rolling(7, center=True).mean(), color=c, lw=lw, label=name)
ax2.plot([], [], color="#b8bec8", lw=1.5, label="其他球員")
for ax, title in [(ax1, "奪冠前後 60 天（逐日）"), (ax2, "兩年走勢（7 日移動平均）")]:
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")  # 1000 比 10³ 好讀，也避開中文字型缺負號
    ax.axhline(1, color="gray", ls="--", lw=1)
    ax.axvline(0, color="crimson", lw=1)
    ax.set_title(title)
    ax.set_xlabel("距奪冠日（2024-11-24）天數")
    ax.grid(alpha=.3, which="both")
ax1.set_ylabel("關注度（奪冠前基準的倍數，對數軸）")
ax2.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=9, title="一年後最持久的 3 人上色", title_fontsize=9)
# 事件標記：與網站共用 web/events.json；兩張子圖都標（左圖只標落在範圍內的），編號分 4 層錯開
events = json.loads(Path("web/events.json").read_text(encoding="utf-8"))["events"]
for ax in (ax1, ax2):
    lo, hi = ax.get_xlim()
    for i, e in enumerate(events):
        x = (pd.Timestamp(e["date"]) - D0).days
        if not lo <= x <= hi:
            continue
        ax.axvline(x, color="crimson", alpha=.35, ls=":", lw=1)
        if ax is ax2 and -14 <= x <= 60:
            continue  # 這段已在左圖逐日標號，右圖只畫線避免編號擠成一團
        ax.text(x, .975 - (i % 4) * .045, str(i + 1), transform=ax.get_xaxis_transform(), ha="center", va="center",
                color="white", fontsize=7, weight="bold", bbox=dict(boxstyle="circle,pad=0.2", fc="crimson", ec="none"))
rows = [f"{i + 1:>2}. {e['date']}  {e['label']}" for i, e in enumerate(events)]
per = -(-len(rows) // 3)  # 分 3 欄
for c in range(3):
    fig.text(.01 + c * .33, .25, "\n".join(rows[c * per:(c + 1) * per]), fontsize=9, va="top", linespacing=1.5)
fig.suptitle("冠軍效應有多長？12 強中華隊全體球員的 Wikipedia 關注度", fontsize=15, weight="bold")
fig.text(.01, .01, SOURCE + "；基準 = 奪冠前 90～30 天瀏覽量中位數；事件出處見 reports/why.md", fontsize=8, color="gray")
fig.tight_layout(rect=(0, .27, 1, 1))
fig.savefig(out / "fig_decay.png", dpi=150)

# 圖 2：排行（峰值倍數 / 半衰期 / 一年後倍數）
d = df.dropna(subset=["peak_x"]).set_index("label")
fig, axes = plt.subplots(1, 3, figsize=(17, 2 + .32 * len(d)))
for ax, (col, title, fmt) in zip(axes, [
        ("peak_x", "峰值是基準的幾倍", "{:,.0f}×"),
        ("half_life_days", "半衰期（天，R²<0.7 不列）", "{:.1f} 天"),
        ("new_base_x", "半年～一年後仍是基準的幾倍", "{:.1f}×")]):
    v = d[col].where(d["r2"] >= 0.7) if col == "half_life_days" else d[col]
    v = v.dropna().sort_values()
    ax.barh(v.index, v.values, color=["#3b6fb6" if l in d[d.article.isin(ROSTER)].index else "#b8bec8" for l in v.index])
    for i, val in enumerate(v.values):
        ax.text(val, i, " " + fmt.format(val), va="center", fontsize=9)
    ax.set_title(title)
    ax.margins(x=.25)
    if col == "new_base_x":
        ax.axvline(1, color="gray", ls="--", lw=1)
fig.suptitle("誰最紅、誰退最快、誰留下來？", fontsize=15, weight="bold")
fig.text(.01, .005, SOURCE + "；灰色 = 非 12 強正選名單（賽事頁面、對照球員）", fontsize=8, color="gray")
fig.tight_layout(rect=(0, .015, 1, 1))
fig.savefig(out / "fig_ranking.png", dpi=150)
print("已輸出 reports/fig_decay.png、reports/fig_ranking.png、reports/metrics.csv")
