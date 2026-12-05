# 抖音關注列表導出工具 / Douyin Follow Export

一鍵導出您（Cookie 所屬帳號）的完整關注名單，並可重複執行做增量更新。

| 輸出 | 內容 |
|---|---|
| `followed.txt` | 每個關注對象的主頁網址，一行一個（可直接貼進 DouK-Downloader） |
| `followed.html` | 頭像牆（互動式）：頭像＋昵称＋**粉絲數**，內建 **粉絲數↓ / 粉絲數↑ / 昵称 / 關注順序** 排序鈕與**搜尋框** |
| `followed.json` | 資料主檔（sec_uid／昵称／頭像／粉絲數／獲讚數／作品數），供增量去重 |
| `followed_partNN.txt` | 加 `--split 500` 時額外輸出，每 500 條一檔（DouK 一次餵太多容易出問題） |

**不會重複**：每次執行先載入既有 `followed.json`，只把「新關注的人」附加進去；txt/html 一律由合併後的資料重新產生。

**取關的人預設保留**：資料只增不減。若某人已不在您的關注列表，會被標記 `active: false`（HTML 顯示灰階＋「已取關」徽章），資料仍留在 json／txt 裡。加 `--prune` 才會把他們從 txt／part 檔排除（json 仍保留）。

## 特色 / Features

- **並行抓取**：API 每次最多只回 20 筆（`count` 傳更大也無效），因此改用多執行緒同時抓多頁。實測 4,961 人（249 頁）約 **42 秒**完成。
- **粉絲數與排序**：HTML 內建四種即時排序（粉絲數↓／↑、昵称、關注順序）＋昵称／抖音号搜尋，無需重跑。
- **統計自動刷新**：重跑時即使該人已在名單中，也會用最新資料更新粉絲數／獲讚數（不會再有「粉絲 -」）。
- **增量更新**：重跑只補新關注的人，舊資料不重複。
- **拆分批次檔**：`--split 500` 產生分批檔案。
- **零第三方 HTTP 依賴**：只用標準庫 + `py-mini-racer`（跑抖音 a_bogus 簽名）。

## 安裝 / Install

```
pip install py-mini-racer
```

Python 3.9+（Windows wheel 為 `py2.py3-none-win_amd64`，Python 3.14 亦可）。

## 使用 / Usage

```
# 全量抓取（含粉絲數排序）
python douyin_follow_export.py --cookie-file cookie.txt

# 同時輸出每 500 條一檔的批次檔
python douyin_follow_export.py --cookie-file cookie.txt --split 500

# 自訂並行數（預設 5，建議 3~8；越高越快，但風控風險越高）
python douyin_follow_export.py --cookie-file cookie.txt --concurrency 6 --delay 0.1

# 只抓前 5 頁（測試用）
python douyin_follow_export.py --cookie "sessionid=...; ttwid=..." --pages 5

# 指定排序方式
python douyin_follow_export.py --cookie-file cookie.txt --sort name
```

### 參數 / Options

| 參數 | 說明 | 預設 |
|---|---|---|
| `--cookie` / `--cookie-file` | Cookie 字串或檔案（需含 `sessionid`） | — |
| `--out-prefix` | 輸出檔名前綴 | `followed` |
| `--concurrency` | 同時請求頁數（1~16） | `5` |
| `--delay` | 每個請求額外停頓秒數（含隨機抖動） | `0.15` |
| `--split` | 每 N 條拆一個 txt（0 = 不拆） | `0` |
| `--prune` | 從 txt／part 檔排除已取關的人（json 仍保留全部） | 關閉（＝保留） |
| `--exclude` | 指定排除清單檔（預設讀取工作目錄的 `exclude.txt`） | `./exclude.txt` |
| `--sort` | 輸出順序：`followers`（粉絲多→少）/ `name`（昵称）/ `none`（關注順序）。**同時決定 txt 與 part 檔的排列** | `followers` |
| `--pages` | 最多抓幾頁（0 = 抓到底；測試可設 3） | `0` |
| `--sec-uid` | 指定他人的關注清單 | Cookie 帳號本人 |
| `--js-dir` | 簽名 JS 所在資料夾 | `./js` |

## 在 HTML 裡篩選與排除 / Filtering & excluding in the HTML

打開 `followed.html`（或 `all_followed.html`）後：

- **篩選**：`全部` / `在關注` / `已取關` / `已排除` 四個按鈕，可搭配搜尋框（昵称、抖音号）。
- **排序**：粉絲數 ↓ / ↑、昵称 A→Z、關注順序。
- **批次選取**：卡片左下角方格打勾；`全選目前` 會勾選「目前篩選結果」全部，`清除選取` 取消。
- **下載排除清單**：把選取（若沒選＝目前篩選結果）存成 `exclude.txt`。
- **下載目前清單**：把目前篩選結果存成 `urls.txt`（例如切到「在關注」再下載，就是一份乾淨的清單）。

把 `exclude.txt` 放到工具資料夾（與 `followed.json` 同層，或用 `--exclude 路徑` 指定），下次執行時：

- 這些人**不會**被寫進 `followed.txt` 與 `followed_partNN.txt`（`followed.json` 仍保留資料）。
- 工具會把「目前完整的排除名單」寫回 `exclude.txt`，狀態不會漏。
- **要恢復某人**：從 `exclude.txt` 刪掉那一行，再跑一次即可（該檔為權威來源）。

## 取關的人會怎樣 / Unfollowed accounts

- 資料**只增不減**，取關後仍保留在 `followed.json`，並在 `followed.html` 顯示灰階＋「已取關」徽章。
- 頁面上有 **「只看在關注」** 按鈕可切換隱藏；右上資訊列會顯示「已取關 N」。
- 只有**完整跑完全部頁數**（出現 `Server reports has_more=false`）才會判定誰被取關；中途因 `--pages`、失敗或節流而停止時，一律不改狀態（避免誤標）。
- 想把已取關的人從下載清單移除：加 `--prune`（json 仍留著，隨時可反悔）。
- json 欄位：`active`（是否仍在關注）、`first_seen`、`last_seen`（首次／最後見到日期）。

## 進度訊息怎麼看 / Reading the progress lines

```
page 12/249 (offset 220): 20 fetched, +0 new, +1 this run, store 4962 (3.8s) | ETA ~75s
```

| 欄位 | 意思 |
|---|---|
| `page 12/249` | 已抓頁數／預估總頁數（總數 = API 回報 total ÷ 20） |
| `20 fetched` | 本頁回傳筆數（固定 20，最後一頁可能更少） |
| `+0 new` | 本頁新增幾位「以前沒抓過」的人 |
| `+1 this run` | 這次執行累計新增 |
| `store 4962` | 目前資料主檔總筆數（含之前已存檔的） |
| `ETA` | 依最近 20 頁平均速度估算剩餘時間 |

> 若您之前已抓過，第一頁起 `store` 就會等於 API 的 `total`，所以整場都顯示同一個數字（例如 `store 4962` 且總頁數 249），這是正常的——它代表「資料庫已含全部」，不是卡住。`+0 new` 也正常：代表這段時間沒有新關注。

結束時會印出：`DONE. 249 pages in 83.3s | new this run: 1 | follower counts refreshed: 18 | store: 4962`（`refreshed` = 粉絲數有變動而更新的筆數）。

## 速度與風控 / Speed & Rate Limits

- 單頁固定 20 筆，無法加大；只能靠並行與縮短間隔加速。
- 4,961 人 ≈ 249 頁：`--concurrency 5` 約 42 秒；`--concurrency 1 --delay 1.0` 約 6 分鐘。
- 若出現 `status_code=8`／`2154`，或日誌顯示 `empty response (possible rate limit)`（空回應＝被節流），程式會自動退避重試；持續失敗請降到 `--concurrency 3 --delay 0.5`，並休息幾分鐘。
- 每 20 頁會自動存檔（`checkpoint saved`），中斷後重跑可從既有資料續抓。
- 請自行評估使用頻率，遵守平台條款。

## 排錯 / Troubleshooting

| 症狀 | 處理 |
|---|---|
| `No usable Cookie` | Cookie 檔需單行完整內容且含 `sessionid=` |
| `Missing dependency` | `pip install py-mini-racer` |
| 一直 `API status_code=` | Cookie 過期，重抓（見 `cookie.example.txt`） |
| 抓到的數量少於主頁顯示 | 已註銷／隱藏帳號計入數字但不回傳，屬正常 |

## 注意事項 / Notes

- Cookie 只在執行時使用，不會寫入任何提交檔案；`cookie.txt` 已列入 `.gitignore`。
- 本工具僅做 GET 讀取，不會關注／取消關注任何帳號。

## 出處 / Credits & License

- `js/` 簽名腳本（`environment.js` / `webmssdk.es5.js` / `a_bogus.js`）出自 [JoeanAmier/TikTokDownloader](https://github.com/JoeanAmier/TikTokDownloader)（GPL-3.0；DouK-Downloader 同源）。
- 本專案依 GPL-3.0 授權（見 `LICENSE`）。

## English

Exports the complete follow list of the account the Cookie belongs to.

- `followed.txt` — profile URLs, one per line, ready to paste into DouK-Downloader
- `followed.html` — interactive avatar wall with **follower counts** and built-in sort buttons (followers ↓/↑, name, follow order) plus a search box
- `followed.json` — data store (sec_uid / nickname / avatar / follower stats) used for incremental de-duplication
- `followed_partNN.txt` — with `--split 500`, chunked files for batch tools that dislike thousands of URLs at once

Re-running is incremental: existing entries are loaded from `followed.json` and never duplicated; only newly followed accounts are appended.

```
pip install py-mini-racer
python douyin_follow_export.py --cookie-file cookie.txt --split 500 --concurrency 5
```

Options: `--prune` (exclude unfollowed accounts from txt/part; the json always keeps them), `--exclude PATH` (exclusion list, default `./exclude.txt`), `--cookie` / `--cookie-file` (needs `sessionid`), `--out-prefix` (default `followed`), `--concurrency` (parallel requests, 1–16, default 5), `--delay` (extra pause per request in seconds, default 0.15), `--split N` (chunked txt files), `--sort followers|name|none` (default followers; also sets the order inside the txt and chunk files), `--pages N` (0 = all), `--sec-uid` (someone else's list), `--js-dir` (signing scripts folder).

Every 20 pages the tool writes a checkpoint to `followed.json`, so an interrupted run resumes without re-fetching everything. If the response body comes back empty the tool prints `empty response (possible rate limit)` and backs off — lower `--concurrency` and wait a while.

The API caps each response at 20 profiles (`count` is ignored beyond that), so the tool fetches pages in parallel: ~4,961 accounts (249 pages) in about 42 seconds with `--concurrency 5`, versus ~6 minutes sequentially. If you hit rate limiting (`status_code=8`), lower `--concurrency` (3) and raise `--delay` (0.5).

Get the Cookie from DevTools → Network → any douyin.com request → Request Headers → cookie (must contain `sessionid`); see `cookie.example.txt`. The Cookie is never written to any committed file.
