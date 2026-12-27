# 4-AI Chrome Roundtable

[繁體中文](README.md) | **English**

A single-file, zero-dependency Python tool for macOS that puts **Claude, Grok, ChatGPT and Gemini** in the same meeting, with no API keys. It drives the four Chrome windows you are already logged in to, using a local web console and AppleScript, so each AI sees what you and the others have said.

I built this for my own use and am sharing it in case it helps someone else.

## Why drive the web apps instead of using OpenRouter or an API?

Many multi-AI chat projects (such as `llm-council`, `talkio` and `agent-roundtable`) run on OpenRouter or the vendors' APIs. I wanted to use the web apps directly, for two reasons:

1. **An API has no personal memory or context.** A model called through an API starts from a blank page every time, so you have to explain your background, past projects, preferences and constraints again. The web apps you already use can draw on their own **cross-chat memory and Project settings**, if your account has them turned on. It is a bit like meeting with four advisers who already know you.
2. **No paying twice.** Web subscriptions and API usage are billed separately. This tool uses the free or paid web accounts you already have, so the extra cost is **$0**.

## What it does

* **Delta sync.** The tool tracks which messages each AI has already seen. When you call on `@Claude` alone, it sends only the messages Claude hasn't seen yet, not the whole transcript, so you can jump in at any point.
* **Four AIs.** Supports `claude.ai`, `grok.com`, `chatgpt.com` and `gemini.google.com`.
* **One Python file.** No Chrome extension and no `pip install`. It uses the Chrome tabs you are already logged in to.
* **Fallbacks for capturing replies.** It reads replies with CSS selectors first. If that fails, it cuts the text at `[sync#N]` anchors. You can also re-capture a reply by hand, or paste one from the clipboard (Grok and ChatGPT only).

## Similar projects

There are quite a few projects that get web-based AIs talking to each other. These are worth a look too:

* [axtonliu/ai-roundtable](https://github.com/axtonliu/ai-roundtable): a Chrome extension for Claude, ChatGPT and Gemini, where the AIs can critique each other
* [TED-H-com/multi-ai-chat](https://github.com/TED-H-com/multi-ai-chat): a Chrome side panel that supports all four AIs, with debate and roundtable modes
* [rpgentry74/AI-Switchboard](https://github.com/rpgentry74/AI-Switchboard): Python with a local web console, for Linux

## Features

The console is in Traditional Chinese. These are the main buttons:

| Button | What it does |
| --- | --- |
| `@All 同步送出` | Sends the latest messages to all four AIs at once. They answer independently and the replies go into the shared transcript. Good for a blind first round, so the first speaker doesn't sway the rest. |
| `@Relay 依序接力` | Claude → Grok → ChatGPT → Gemini take turns, each seeing what the previous one just said. |
| `@Claude` / `@Grok` / `@ChatGPT` / `@Gemini` | Calls on one AI. Leave the input box empty to pass it the others' latest messages for a rebuttal or follow-up. |
| `停止並收錄` | Stops waiting and saves whatever has been generated so far. |
| `補抓` | Re-captures the latest reply from one window. |
| `貼上` | Adds a reply from the clipboard (Grok and ChatGPT only). |
| `匯出 .md` | Exports the whole meeting as a Markdown file. |

## Quick start (macOS)

### Requirements

* macOS and Google Chrome
* Python 3, with no third-party packages. If `python3` is missing, install Apple's Command Line Tools with `xcode-select --install`.

### Steps

1. **Allow Chrome to be scripted (once only).**
   In the Chrome menu bar, choose **View → Developer → Allow JavaScript from Apple Events**.
2. **Open the AI tabs.**
   Log in to Claude, Grok, ChatGPT and Gemini in Chrome, ideally with a fresh chat in each.
3. **Start the console.**
   ```bash
   python3 chrome_meeting.py
   ```
   Your browser opens the local console at `http://127.0.0.1:8765`.
4. **Check the connection and start.**
   Click **`檢查連線 / Debug`** at the top right. When all four windows show `✅`, type your opening message in the box at the bottom.

## Known limitations

* The tool works by injecting JavaScript into each site's page. It is meant for personal use on your own machine; please check each platform's terms of service.
* Keep only one tab open per AI site, so messages don't go to the wrong chat.
* If a redesign stops replies from being captured, use `補抓`, or copy the reply with `Cmd+C` and click `貼上` (Grok and ChatGPT). You can also update the CSS selectors in `SITES` at the top of the script.

## AI assistance

The code was written with Google Gemini. The project is maintained by [yungshan629](https://github.com/yungshan629).

## License

MIT
