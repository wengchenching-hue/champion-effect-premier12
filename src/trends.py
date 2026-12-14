"""Google Trends：整理手動下載的 CSV，並比較「同一查詢、不同日期下載」的差異（可重現性查證）。
用法：python src/trends.py
檔名規則：data/raw/trends_<查詢代號>_<下載日YYYYMMDD>.csv（Google Trends 網頁「下載 CSV」的原檔，只改檔名）
輸出：data/processed/trends_long.csv、reports/trends_repro.csv、reports/fig_trends.png"""
import io, re, sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/attention-decay"))
from decay import D0, metrics


def parse(text):
    """Google Trends CSV → 寬表格（index=日期，欄=關鍵字，值 0–100）。"<1" 記為 0.5。"""
    lines = text.lstrip("﻿").splitlines()
    start = next(i for i, l in enumerate(lines) if "," in l)  # 跳過「類別：所有類別」與空行
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])), index_col=0, parse_dates=True)
    df.columns = [re.sub(r"\s*[:：]\s*\(.*\)$", "", c).strip() for c in df.columns]  # 「棒球: (台灣)」→「棒球」
    return df.replace("<1", 0.5).apply(pd.to_numeric)


def compare(a, b):
    """同一關鍵字兩次下載的差異。"""
    a, b = a.align(b, join="inner")
    d = (a - b).abs()
    return {"days": len(a), "pearson_r": a.corr(b), "mean_abs_diff": d.mean(), "max_abs_diff": d.max(),
            "peak_a": a.idxmax().date(), "peak_b": b.idxmax().date()}


def _selftest():
    sample = "類別：所有類別\n\n天,棒球: (台灣),中華職棒: (台灣)\n2024-11-23,40,<1\n2024-11-24,100,3\n"
    df = parse(sample)
    assert list(df.columns) == ["棒球", "中華職棒"] and df.loc["2024-11-23", "中華職棒"] == 0.5, df
    c = compare(df["棒球"], df["棒球"] + 2)
    assert c["mean_abs_diff"] == 2 and c["pearson_r"] > 0.999, c


if __name__ == "__main__":
    _selftest()
    files = sorted(Path("data/raw").glob("trends_*_*.csv"))
    if not files:
        sys.exit("data/raw 裡沒有 trends_*.csv。下載步驟見 reports/trends_howto.md")
    groups = {}
    for f in files:
        query, day = f.stem.rsplit("_", 1)
        groups.setdefault(query.removeprefix("trends_"), []).append((day, parse(f.read_text(encoding="utf-8-sig"))))

    long, repro, plots = [], [], []
    for q, dl in groups.items():
        for day, df in dl:
            long.append(df.reset_index(names="date").melt("date", var_name="keyword")
                        .assign(source="google_trends", query=q, downloaded=day))
        if len(dl) < 2:
            print(f"{q}：只有 1 次下載（{dl[0][0]}），需要不同日期再下載一次才能比較")
        (d1, a), (d2, b) = dl[0], dl[-1]  # 最早與最晚兩次
        for kw in a.columns.intersection(b.columns) if len(dl) > 1 else a.columns:
            row = {"query": q, "keyword": kw, "download_1": d1, "download_2": d2}
            if len(dl) > 1:
                row |= compare(a[kw], b[kw])
            daily = a.index.to_series().diff().dt.days.median() == 1
            if daily:  # 週資料無法套用以天為單位的指標
                for tag, df in [("1", a), ("2", b)][: len(dl)]:
                    m = metrics(df[kw].asfreq("D"))
                    row |= {f"peak_x_{tag}": m["peak_x"], f"half_life_{tag}": m["half_life_days"],
                            f"r2_{tag}": m["r2"], f"days_back_2x_{tag}": m["days_back_2x"]}
            repro.append(row)
            plots.append((q, kw, dl))

    Path("data/processed").mkdir(parents=True, exist_ok=True)
    pd.concat(long)[["date", "source", "query", "keyword", "value", "downloaded"]].to_csv(
        "data/processed/trends_long.csv", index=False, encoding="utf-8-sig")
    r = pd.DataFrame(repro)
    r.round(3).to_csv("reports/trends_repro.csv", index=False, encoding="utf-8-sig")
    print(r.round(2).to_string(index=False))

    plt.rcParams["font.family"] = ["Microsoft JhengHei", "sans-serif"]
    fig, axes = plt.subplots(len(plots), 1, figsize=(11, 2.6 * len(plots)), squeeze=False)
    for ax, (q, kw, dl) in zip(axes[:, 0], plots):
        for (day, df), c in zip(dl, ["#3b6fb6", "crimson", "#e69f00", "gray"]):
            ax.plot(df.index, df[kw], color=c, lw=1.4, alpha=.85, label=f"{day} 下載")
        ax.axvline(D0, color="black", lw=1, ls=":")
        ax.set_title(f"{kw}（查詢：{q}）", fontsize=11, loc="left")
        ax.set_ylabel("相對熱度 0–100")
        ax.legend(fontsize=8, loc="upper right")
        ax.grid(alpha=.3)
    fig.suptitle("Google Trends：同一查詢、不同日期下載的結果（點線 = 2024-11-24 奪冠日）", fontsize=13, weight="bold")
    fig.text(.01, .005, "資料來源：Google Trends（台灣，網頁手動下載 CSV）；0–100 為同一次查詢內的相對值，不同查詢不可直接相比",
             fontsize=8, color="gray")
    fig.tight_layout(rect=(0, .02, 1, 1))
    fig.savefig("reports/fig_trends.png", dpi=150)
    print("已輸出 data/processed/trends_long.csv、reports/trends_repro.csv、reports/fig_trends.png")
