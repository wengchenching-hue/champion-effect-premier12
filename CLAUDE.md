# CLAUDE.md — 冠軍效應有多長？12 強奪冠後的關注度追蹤

## 專案一句話
量化「2024 世界棒球 12 強賽中華隊奪冠」（2024-11-24，東京巨蛋 4:0 勝日本）之後，台灣社會對棒球的關注度**多快退燒、退到哪裡、有沒有留下長期墊高**。

完整需求見 [docs/PRD.md](docs/PRD.md)。

## 核心問題（所有分析都要回答其中至少一題）
1. **峰值**：關注度在哪一天達到最高？是基準的幾倍？
2. **半衰期**：從峰值掉到一半要幾天？（指數衰減擬合）
3. **新基準**：退燒後的穩定水位，比奪冠前高多少？（= 長期效應）
4. **外溢**：熱度有沒有轉進中職（2025 球季進場、球員/球隊搜尋）？

## 技術棧
- Python 3.11+、`pandas`、`requests`、`matplotlib`、`scipy`（只用 `curve_fit`）
- 不用資料庫：原始資料存 CSV，一個來源一個檔
- 不做網頁後端；成果是腳本產出的圖表 + `reports/` 下的 Markdown 報告
- 查詢網站 `web/index.html`：單一靜態頁，瀏覽器直接呼叫 Wikimedia API、用 Chart.js（CDN）畫圖。
  指標計算（基準、峰值、半衰期）在 JS 與 `.claude/skills/attention-decay/decay.py` 各有一份，**改其中一份必須同步改另一份**，並確認兩邊數字一致。

## 資料夾結構
```
data/raw/        # 抓下來的原始資料，永不手改；檔名：<來源>_<關鍵字>_<抓取日>.csv
data/processed/  # 清理後、統一成 (date, source, keyword, value) 長表格
src/plot.py      # 抓球員維基資料、出圖、metrics.csv（球員清單在檔案開頭 ARTICLES）
src/fig_compare.py  # 主問題 1：搜尋熱度 vs 台灣棒球相關維基（31 條目合計）兩條曲線，實際日期
src/fig_main.py  # 主圖：搜尋熱度 vs 維基兩條線，標出回到 2 倍 / 回到基線（只讀 data/raw）
src/controls.py  # 對照事件（2023 WBC、日本奪冠、日本決賽落敗）
src/trends.py    # 整理手動下載的 Google Trends CSV，並比較兩次下載的差異
src/fetch_cpbl_games.py  # 中職 2023–2025 逐場進場人數（與官網年度總數核對）
src/cpbl.py      # 中職外溢：排除大巨蛋的固定效果迴歸、每月年增率
.claude/skills/attention-decay/decay.py  # 指標計算（fetch / metrics / days_back），含自我測試
web/index.html   # 查詢網站（無後端）
web/events.json  # 圖上標示的事件清單（網站與 src/plot.py 共用；新增事件只改這裡，並在 reports/why.md 附出處）
reports/         # 結論報告與圖片
```

## 資料來源（優先順序）
| 來源 | 用途 | 備註 |
|---|---|---|
| Wikimedia Pageviews API | 每日條目瀏覽量（中/日/英文維基） | 官方 API、免金鑰、最可靠，**首選** |
| Google Trends | 搜尋熱度（相對值 0–100） | 非官方套件易被限流；只能比同一次查詢內的相對值 |
| 中華職棒官網公開數據 | 2023–2025 每場進場人數 | 驗證「外溢」用；手動或爬蟲，需註明出處 |
| 新聞 / 社群聲量 | 選用 | 只在有合法公開來源時才做 |

## 分析約定（重要）
- **事件日 D0 = 2024-11-24**。時間軸一律用「距 D0 天數」對齊。
- **基準期** = D0 前 90 天到前 30 天的中位數（避開賽事進行中的升溫）。
- 關注度一律表示成 **基準的倍數**（value / baseline），不同來源才能放一起比。
- 半衰期：對峰值後資料擬合 `y = base + A·e^(−t/τ)`，半衰期 = `τ·ln2`。擬合失敗要明說，不可硬湊數字。
- Google Trends 的不同查詢不可直接拼接；跨期需用重疊區間重新縮放並在報告註明。
- 每張圖標示資料來源與抓取日期。

## 程式風格
- 最少程式碼解決問題；不寫用不到的參數、類別或設定檔
- 抓取腳本要有逾時與錯誤處理；呼叫外部 API 要帶通用 User-Agent（不放個人資訊）並控制頻率
- `analyze.py` 的計算函式要有對應的 `tests/` 小測試（用人工合成的衰減曲線驗證半衰期）
- 文件與報告用繁體中文；程式碼識別字用英文

## 常用指令
```powershell
pip install pandas requests matplotlib scipy pytest
python src/plot.py                                   # 抓資料 + 出圖 + metrics.csv
python -m http.server 8000                           # 開網站（從根目錄，結論頁才讀得到 reports/ 的圖）→ http://localhost:8000
```

## 不要做
- 不要把 `data/raw/` 的檔案覆寫或手改
- 不要在報告中寫出無資料支撐的數字（例如沒抓到的進場人數）
- 不要把相關性寫成因果（「奪冠導致進場增加」需搭配對照與保留措辭）
