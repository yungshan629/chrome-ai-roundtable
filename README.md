# 4-AI Chrome Roundtable（免 API 多 AI 圓桌會議控制器）

**繁體中文** | [English](README.en.md)

一支零外部套件依賴的單檔 Python 小工具（macOS 專用）。透過本機網頁控制台與 AppleScript 直接遙控你已經登入好的 **Claude、Grok、ChatGPT、Gemini** 四個 Chrome 視窗，讓四位 AI 真正看到你與彼此的發言，一起開會討論。

## 為什麼不用 OpenRouter / API，而是直接操控網頁版？

市面上多數多 AI 群聊專案（如 `llm-council`、`talkio`、`agent-roundtable`）都是透過 OpenRouter 或各家 API 運作，這會帶來兩個實際痛點：

1. **沒有你的個人記憶與脈絡（最大差別）**：透過 API 呼叫的模型每次開局都是一張白紙，你得把自己的背景、過往專案、偏好與限制重新打一遍。直接操控你原本訂閱、日常使用的網頁版 AI，能完整保留各家累積的**跨對話記憶（Memory）、歷史脈絡與專屬 Project 設定**——等於把四位本來就認識你、且各有所長的顧問拉進同一個會議室。
2. **不用重複花錢**：網頁版訂閱會員與 API 費用完全分開計算。本工具直接沿用你既有的免費／付費網頁版帳號額度，額外成本為 **$0**。

## 與其他同類網頁版專案的差異

* **真正的「增量同步（Delta Sync）」**：程式會追蹤每位 AI 已看過的發言 ID。當你單獨點 `@Claude` 時，只會把 **Claude 上次發言之後，你與其他 AI 的新增發言** 打包貼給它，不用每次重貼整場紀錄，既省上下文額度、也方便中途隨時插話。
* **四家一次到齊**：同時支援 `claude.ai`、`grok.com`、`chatgpt.com`、`gemini.google.com`。
* **零安裝、零依賴**：不需安裝第三方 Chrome 外掛、不用 `pip install`，也不必在獨立桌面軟體裡重新登入四個帳號。
* **防網頁改版雙軌擷取**：優先使用 CSS selector 抓取回覆；若網站改版抓不到，自動啟用 `[sync#N]` 錨點截字法備援，並附帶一鍵「補抓」與「從剪貼簿貼上」保底，不讓整場會議卡死。

## 功能一覽

* `@All 同步送出`：將最新發言同步送給 4 個視窗，同時獨立回答並自動收錄進共享會議紀錄（適合第一輪盲測，避免先發言者帶風向）。
* `@Relay 依序接力`：依序由 Claude → Grok → ChatGPT → Gemini 發言，下一位會立刻看到上一位剛講完的內容。
* `@Claude / @Grok / @ChatGPT / @Gemini`：單獨點名特定 AI；輸入框留白直接點擊，也能把其他人剛說的話同步給它反擊或補充。
* `匯出 .md`：一鍵將整場會議紀錄存成 Markdown 檔。

## 快速開始（macOS）

### 環境需求
* macOS + Google Chrome
* Python 3（系統內建即可，免安裝任何第三方套件）

### 啟動步驟

1. **開啟 Chrome 權限（僅需設定一次）**：
   點擊 Chrome 上方選單列 **檢視（View） → 開發人員（Developer） → 允許來自 Apple Events 的 JavaScript（Allow JavaScript from Apple Events）**。
2. **開啟 AI 分頁**：
   在 Chrome 開啟並登入你要參與開會的網頁（Claude、Grok、ChatGPT、Gemini，建議各開一個乾淨的新對話分頁）。
3. **執行控制台**：
   ```bash
   python3 chrome_meeting.py
   ```
   瀏覽器會自動開啟本機控制台 `http://127.0.0.1:8765`。
4. **檢查連線並開會**：
   先點右上角 **「檢查連線 / Debug」** 確認四個視窗狀態皆為 `✅`，即可在下方輸入框開始討論。

## 已知限制與提醒

* 本工具透過前端 DOM 注入運作，僅供個人本機輔助使用，請留意各平台之服務條款。
* 每個 AI 網站建議在 Chrome 中只保留一個對應分頁，避免程式送錯對話串。
* 若某家網站前端改版導致無法自動擷取回覆，可先用介面上的 **「補抓」** 或手動 `Cmd+C` 後點擊 **「貼上」** 繼續開會，或修改程式頂端 `SITES` 中的 CSS selector。

## AI 協作說明

程式碼由 Google Gemini 協助撰寫，專案由 [yungshan629](https://github.com/yungshan629) 維護。

## License

MIT
