# 4-AI Chrome Roundtable（免 API 多 AI 圓桌會議控制器）

**繁體中文** | [English](README.en.md)

一支零外部套件依賴的單檔 Python 小工具（macOS 專用）。透過本機網頁控制台與 AppleScript 直接遙控你已經登入好的 **Claude、Grok、ChatGPT、Gemini** 四個 Chrome 視窗，讓四位 AI 真正看到你與彼此的發言，一起開會討論。

這是我自己在用的小工具，順便分享出來。

## 為什麼不用 OpenRouter / API，而是直接操控網頁版？

很多多 AI 群聊專案（如 `llm-council`、`talkio`、`agent-roundtable`）都是透過 OpenRouter 或各家 API 運作。我想直接用網頁版，原因有兩個：

1. **API 沒有你的個人記憶與脈絡**：透過 API 呼叫的模型每次開局都是一張白紙，你得把自己的背景、過往專案、偏好與限制重新打一遍。直接操控你原本訂閱、日常使用的網頁版 AI，可以沿用各家累積的**跨對話記憶（Memory）與 Project 設定**（看你的帳號有沒有開啟），像是找四位本來就認識你的顧問來開會。
2. **不用重複花錢**：網頁版訂閱會員與 API 費用完全分開計算。本工具直接沿用你既有的免費／付費網頁版帳號額度，額外成本為 **$0**。

## 特點

* **增量同步**：程式會記錄每位 AI 已看過的發言。單獨點 `@Claude` 時，只會把它還沒看過的新發言貼過去，不用每次重貼整場紀錄，也方便中途插話。
* **支援四家**：`claude.ai`、`grok.com`、`chatgpt.com`、`gemini.google.com`。
* **單一 Python 檔**：不用裝 Chrome 外掛、不用 `pip install`，直接用你已登入的 Chrome 分頁。
* **抓不到回覆時有備援**：先用 CSS selector 抓取回覆，抓不到就改用 `[sync#N]` 錨點截字，也可以手動「補抓」或「從剪貼簿貼上」（目前只有 Grok 和 ChatGPT）。

## 類似的專案

用網頁版讓多個 AI 對話的專案不少，也可以看看這幾個：

* [axtonliu/ai-roundtable](https://github.com/axtonliu/ai-roundtable)：Chrome 外掛，支援 Claude、ChatGPT、Gemini，可以互相評論
* [TED-H-com/multi-ai-chat](https://github.com/TED-H-com/multi-ai-chat)：Chrome 側邊欄，四家都支援，有辯論和圓桌模式
* [rpgentry74/AI-Switchboard](https://github.com/rpgentry74/AI-Switchboard)：Python 加本機控制台，支援 Linux

## 功能一覽

* `@All 同步送出`：將最新發言同步送給 4 個視窗，同時獨立回答並自動收錄進共享會議紀錄（適合第一輪盲測，避免先發言者帶風向）。
* `@Relay 依序接力`：依序由 Claude → Grok → ChatGPT → Gemini 發言，下一位會立刻看到上一位剛講完的內容。
* `@Claude / @Grok / @ChatGPT / @Gemini`：單獨點名特定 AI；輸入框留白直接點擊，也能把其他人剛說的話同步給它反擊或補充。
* `匯出 .md`：一鍵將整場會議紀錄存成 Markdown 檔。

## 快速開始（macOS）

### 環境需求
* macOS + Google Chrome
* Python 3（免安裝任何第三方套件；如果沒有 `python3`，可用 `xcode-select --install` 安裝 Apple 的 Command Line Tools）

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
* 若某家網站前端改版導致無法自動擷取回覆，可先用介面上的 **「補抓」** 或手動 `Cmd+C` 後點擊 **「貼上」**（目前只有 Grok 和 ChatGPT）繼續開會，或修改程式頂端 `SITES` 中的 CSS selector。

## AI 協作說明

程式碼由 Google Gemini 協助撰寫，專案由 [yungshan629](https://github.com/yungshan629) 維護。

## License

MIT
