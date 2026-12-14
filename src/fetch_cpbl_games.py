"""抓中職 2023–2025 例行賽逐場進場人數（zxc22.idv.tw「中華職棒觀眾人數分析」整理自官方成績），
存成 data/raw/cpbl_games_<年>_<抓取日>.csv，並與官網年度總數核對。用法：python src/fetch_cpbl_games.py"""
import html, re, time
from datetime import date

import pandas as pd
import requests

UA = {"User-Agent": "attention-decay-study/1.0 (educational project)"}
SEASONS = {2023: 34, 2024: 35, 2025: 36}  # 西元年 → 職棒年
OFFICIAL = pd.read_csv("data/raw/cpbl_attendance_20261214.csv").set_index("year")  # 官網「球迷成長數」

for year, n in SEASONS.items():
    r = requests.post(f"https://zxc22.idv.tw/cpbl{n}/allgame.asp", data={"PgSz": 999, "PageNO": 1},
                      headers=UA, timeout=60)
    r.raise_for_status()
    page = r.content.decode("big5", errors="replace")
    cells = [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
             for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S | re.I)]
    # 一場比賽一列：編號、日期、地點、客隊、主隊、比數、比賽時間、人數、備註（其他列是表頭或全壘打/失誤小列）
    rows = [c[:8] for c in cells if len(c) >= 8 and c[0].isdigit() and "/" in c[1]]
    t = pd.DataFrame(rows, columns=["編號", "日期", "地點", "客隊", "主隊", "比數", "比賽時間", "人數"])
    games = pd.DataFrame({
        "game_no": t["編號"].astype(int),
        "date": pd.to_datetime(t["日期"].str.extract(r"(\d{4}/\d{1,2}/\d{1,2})")[0]),
        "stadium": t["地點"], "away": t["客隊"], "home": t["主隊"],
        "attendance": pd.to_numeric(t["人數"], errors="coerce"),
    }).sort_values(["date", "game_no"])
    games.to_csv(f"data/raw/cpbl_games_{year}_{date.today():%Y%m%d}.csv", index=False, encoding="utf-8-sig")
    off = OFFICIAL.loc[year]
    print(f"{year}：{len(games)} 場、總計 {games.attendance.sum():,.0f} 人"
          f"（官網 {off.games} 場、{off.total_attendance:,}；差 {games.attendance.sum() - off.total_attendance:+,.0f}）")
    time.sleep(2)
