# 冠軍效應有多長？12 強奪冠後的關注度追蹤

2024-11-24 中華隊拿下世界棒球 12 強賽冠軍。這個專案用 Wikipedia 每日瀏覽量，量化奪冠後關注度**多快退燒、退到哪裡、有沒有留下長期效應**。

**🔎 線上查詢網站：https://wengchenching-hue.github.io/champion-effect-premier12/**
（可輸入任何條目、語言與事件日即時查詢）

![衰減曲線](reports/fig_decay.png)
![排行](reports/fig_ranking.png)

## 主要發現（中文維基，抓取日 2026-12-14）
- 所有球員條目在奪冠當天或隔天達到峰值，是平常的 80～6,100 倍；半衰期只有 1～2 天。
- 一年後仍有長期效應：林家正約平常的 7.2 倍，陳傑憲、林昱珉約 2.6～2.7 倍。
- 賽事條目本身反而低於奪冠前；2026 年 3 月球員條目出現第二波高峰。

完整數字見 [reports/metrics.csv](reports/metrics.csv)，方法與限制見 [docs/PRD.md](docs/PRD.md)。

## 專案結構
| 路徑 | 內容 |
|---|---|
| `web/index.html` | 查詢網站（無後端，瀏覽器直接呼叫 Wikimedia API） |
| `src/plot.py` | 抓資料、算指標、出圖 |
| `.claude/skills/attention-decay/` | 指標計算（`decay.py`）與 Claude Code Skill |
| `data/raw/` | 原始瀏覽量 CSV |
| `reports/` | 圖表與指標 |
| `docs/PRD.md` | 規劃書 |

## 本機執行
```powershell
pip install pandas requests scipy matplotlib
python src/plot.py
python -m http.server 8000 --directory web
```

資料來源：[Wikimedia Pageviews API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/)
