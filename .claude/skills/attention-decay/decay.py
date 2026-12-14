"""抓 Wikipedia 每日瀏覽量並計算冠軍效應指標。用法：python decay.py 條目1 條目2 --lang zh"""
import argparse, time, urllib.parse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from scipy.optimize import curve_fit

D0 = pd.Timestamp("2024-11-24")
UA = {"User-Agent": "attention-decay-study/1.0 (educational project)"}


def fetch(article, lang):
    start = (D0 - timedelta(days=180)).strftime("%Y%m%d")
    end = min(D0 + timedelta(days=730), pd.Timestamp(date.today() - timedelta(days=1))).strftime("%Y%m%d")
    title = urllib.parse.quote(article.replace(" ", "_"), safe="")
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"{lang}.wikipedia/all-access/user/{title}/daily/{start}/{end}")
    for attempt in range(5):  # 429 = 被限流：等一下再試
        r = requests.get(url, headers=UA, timeout=30)
        if r.status_code != 429:
            break
        time.sleep(int(r.headers.get("Retry-After", 0)) or 5 * (attempt + 1))
    r.raise_for_status()  # 404 = 條目標題錯誤
    s = pd.Series({pd.Timestamp(i["timestamp"][:8]): i["views"] for i in r.json()["items"]})
    return s.asfreq("D", fill_value=0)  # API 對 0 瀏覽的日子不回傳


def metrics(s):
    base = s[D0 - timedelta(days=90): D0 - timedelta(days=30)].median()
    peak_date = s[D0 - timedelta(days=14): D0 + timedelta(days=30)].idxmax()  # 只看本事件，避免抓到之後的賽事（如 2026 經典賽）
    after = s[peak_date: peak_date + timedelta(days=120)]
    t, y = np.arange(len(after)), after.to_numpy(float)
    out = {"baseline": base, "peak_date": peak_date.date(), "peak_views": int(s[peak_date]),
           "peak_x": s[peak_date] / base if base else np.nan,
           "month_x": s[D0 + timedelta(days=23): D0 + timedelta(days=37)].median() / base if base else np.nan,
           "half_life_days": np.nan, "r2": np.nan,
           "new_base_x": s[D0 + timedelta(days=180): D0 + timedelta(days=365)].median() / base if base else np.nan}
    try:
        f = lambda t, b, a, tau: b + a * np.exp(-t / tau)
        p, _ = curve_fit(f, t, y, p0=(y[-1], y[0] - y[-1], 7), bounds=([0, 0, 0.1], [np.inf, np.inf, 1000]))
        out["half_life_days"] = p[2] * np.log(2)
        out["r2"] = 1 - ((y - f(t, *p)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    except (RuntimeError, ValueError):
        pass  # 擬合失敗：half_life 留 NaN，報告中須註明
    return out


def _selftest():
    idx = pd.date_range(D0 - timedelta(days=180), D0 + timedelta(days=400))
    t = np.clip((idx - D0).days, 0, None)
    s = pd.Series(100 + np.where((idx - D0).days >= 0, 5000 * np.exp(-t / 10), 0), index=idx)
    m = metrics(s)
    assert abs(m["half_life_days"] - 10 * np.log(2)) < 0.05 * 10 * np.log(2), m
    assert m["peak_date"] == D0.date() and m["r2"] > 0.99, m


if __name__ == "__main__":
    _selftest()
    ap = argparse.ArgumentParser()
    ap.add_argument("articles", nargs="+")
    ap.add_argument("--lang", default="zh")
    a = ap.parse_args()
    Path("data/raw").mkdir(parents=True, exist_ok=True)
    rows = []
    for art in a.articles:
        s = fetch(art, a.lang)
        s.rename("views").to_csv(f"data/raw/wiki_{a.lang}_{art}_{date.today():%Y%m%d}.csv", index_label="date")
        rows.append({"article": art, **metrics(s)})
        time.sleep(0.2)
    print(pd.DataFrame(rows).round(2).to_string(index=False))
