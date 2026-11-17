V20261117001

# 抖音關注列表導出工具 / Douyin Follow Export

把您（Cookie 所屬帳號）的全部關注名單一鍵導出：

- `followed.txt` — 每個關注對象的主頁網址（一行一個，可直接貼進 DouK-Downloader 批次下載）
- `followed.html` — 頭像牆（頭像＋昵称，點卡片開主頁）
- `followed.json` — 資料主檔（sec_uid／昵称／頭像，供增量去重）

**已有清單不會重複**：執行時會載入既有 `followed.json`，只把「新關注的人」附加進去；同一輪抓取也會內部去重。

批量工具（如 DouK-Downloader）一次餵數千條容易出問題時，加 `--split 500`：會額外輸出 `followed_part01.txt`、`followed_part02.txt`…每檔最多 500 條，分批餵入較穩。

Export your entire following list (the account associated with the Cookie) in one click:

- `followed.txt` — the profile URL of each followed account (one per line; can be pasted directly into DouK-Downloader for batch downloading)
- `followed.html` — an avatar wall (avatar + nickname; click a card to open the profile)
- `followed.json` — the main data file (sec_uid / nickname / avatar, for incremental deduplication)

**Existing lists will not be duplicated**: when run, the existing `followed.json` will be loaded, and only “newly followed accounts” will be appended; deduplication will also be performed within the same scraping run.

For batch tools (such as DouK-Downloader) that may run into issues when fed thousands of entries at once, add `--split 500`: this will additionally output `followed_part01.txt`, `followed_part02.txt`, etc., with a maximum of 500 entries per file, making batch feeding more stable.

## 安裝 / Install

```
pip install py-mini-racer
```

Python 3.9+（簽名用 `js/` 資料夾腳本，來源見下方出處）。
Python 3.9+ (the scripts in the js/ folder are used for signing; source attribution is provided below).

## 使用 / Usage

```
python douyin_follow_export.py --cookie-file cookie.txt
python douyin_follow_export.py --cookie-file cookie.txt --out-prefix all_followed
python douyin_follow_export.py --cookie-file cookie.txt --split 500
python douyin_follow_export.py --cookie "sessionid=...; ttwid=..." --pages 5
```

Cookie 取得：瀏覽器 F12 → Network → 任何 douyin.com 請求 → Request Headers → 整段 cookie 值（需已登入、含 sessionid）。Cookie 只在執行時使用，絕不會寫進任何提交檔案；`cookie.txt` 已列入 .gitignore。或參見`cookie.example.txt`。

可選參數：`--out-prefix` 輸出前綴（預設 followed）、`--pages` 只抓前 N 頁（測試用）、`--delay` 每頁間隔秒（預設 1.0，建議維持 ≥0.5）、`--split` 每 N 條拆檔、`--sec-uid` 指定他人的關注清單。

Obtaining the Cookie: In the browser, press F12 → Network → any douyin.com request → Request Headers → the entire cookie value (you must be logged in, and it must contain sessionid). Alternatively, please refer to `cookie.example.txt`.
The Cookie is used only at runtime and will never be written to any submitted file; cookie.txt has been added to .gitignore.

Optional parameters: 
`--out-prefix` output prefix (default: followed), 
`--pages` fetch only the first N pages (for testing), 
`--delay` interval in seconds between pages (default: 1.0; maintaining ≥0.5 is recommended), 
`--split` split into separate files every N entries, 
`--sec-uid` specify another user’s following list.

## 注意事項 / Notes

- 個人主頁顯示的關注數可能略高於可導出數（已註銷／查封帳號計入數字但不回傳）。
- 請合理限速、遵守平台服務條款；本工具為個人用途。
- 首次執行請先 `pip install py-mini-racer`。

- The following count shown on a profile may be slightly higher than the number that can be exported (deactivated or banned accounts are included in the count but are not returned).
- Please apply reasonable rate limiting and comply with the platform’s Terms of Service; this tool is intended for personal use.
- Before running the tool for the first time, please install the required dependency by running `pip install py-mini-racer`.

## 出處 / Credits & License

- `js/` 簽名腳本（environment.js / webmssdk.es5.js / a_bogus.js）出自 [JoeanAmier/TikTokDownloader](https://github.com/JoeanAmier/TikTokDownloader)（GPL-3.0，DouK-Downloader 亦源自同一計畫）。
- 本專案依 GPL-3.0 授權（見 LICENSE）。

## 簡化版本 / Simplified version

將此工具指向已登入的抖音網頁 Cookie；它會分頁抓取你的完整關注列表，並導出主頁網址（txt，可直接用於 DouK-Downloader）、頭像牆 HTML 及合併後的 JSON。既有條目不會重複——每次執行只會附加新關注的人。
請先執行 `pip install py-mini-racer`，然後執行 `python douyin_follow_export.py --cookie-file cookie.txt`。

Point it at a logged-in Douyin web Cookie; it pages through your full follow list and exports homepage URLs (txt, ready for DouK-Downloader), 
an avatar-wall HTML and a merged JSON. Existing entries are never duplicated — each run only appends newly added follows. `pip install py-mini-racer`, then `python douyin_follow_export.py --cookie-file cookie.txt`.