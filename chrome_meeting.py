import json
import re
import secrets
import subprocess
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ===== 4 個 AI 視窗設定 =====
SITES = {
    "claude": {
        "name": "Claude",
        "url": "claude.ai",
        "input": ['div.ProseMirror[contenteditable="true"]', 'div[contenteditable="true"]'],
        "send": ['button[aria-label="Send message"]', 'button[aria-label="Send Message"]', 'button[aria-label*="傳送"]'],
        "stop": ['[data-is-streaming="true"]', 'button[aria-label="Stop response"]', 'button[aria-label*="Stop"]', 'button[aria-label*="停止"]'],
        "msgs": ['.font-claude-response', '.font-claude-message', '[data-testid="assistant-message"]'],
    },
    "grok": {
        "name": "Grok",
        "url": "grok.com",
        "input": ['div.ProseMirror[contenteditable="true"]', 'textarea', 'div[contenteditable="true"]'],
        "send": ['button[type="submit"][aria-label*="Submit"]', 'button[aria-label*="Send"]', 'button[aria-label*="傳送"]', 'button[type="submit"]'],
        "stop": ['button[aria-label*="Stop"]', 'button[aria-label*="停止"]'],
        "msgs": ['.response-content-markdown', '[class*="response-content"]', 'main .markdown', 'main .prose', '.message-bubble .markdown', '.message-bubble'],
    },
    "chatgpt": {
        "name": "ChatGPT",
        "url": "chatgpt.com",
        "input": ['#prompt-textarea', 'div[contenteditable="true"]'],
        "send": ['button[data-testid="send-button"]', 'button[aria-label*="Send"]', 'button[aria-label*="傳送"]'],
        "stop": ['button[data-testid="stop-button"]', 'button[aria-label*="Stop"]', 'button[aria-label*="停止"]'],
        "msgs": [
            '[data-message-author-role="assistant"] .markdown',
            '[data-message-author-role="assistant"]',
            'article[data-turn="assistant"] .markdown',
            'article[data-turn="assistant"]',
            'main article .markdown',
            'main .markdown.prose',
        ],
    },
    "gemini": {
        "name": "Gemini",
        "url": "gemini.google.com",
        "input": ['rich-textarea .ql-editor[contenteditable="true"]', '.ql-editor[contenteditable="true"]', 'div[contenteditable="true"]'],
        "send": ['button.send-button', 'button[aria-label*="Send"]', 'button[aria-label*="傳送"]', 'button[aria-label*="提交"]'],
        "stop": ['button[aria-label*="Stop"]', 'button[aria-label*="停止"]', '.stop-icon'],
        "msgs": ['model-response message-content', 'model-response .markdown', 'model-response'],
    },
}

APPLESCRIPT = r"""
on run argv
    set targetPattern to item 1 of argv
    set jsCode to item 2 of argv
    tell application "Google Chrome"
        repeat with w in windows
            repeat with t in tabs of w
                if URL of t contains targetPattern then
                    return execute t javascript jsCode
                end if
            end repeat
        end repeat
    end tell
    return "__TAB_NOT_FOUND__"
end run
"""

# 零 getComputedStyle、零 reflow 的高速文字擷取
GET_STATE_JS_TEMPLATE = r"""
(() => {
  const CFG = __CFG__;
  const JUNK_SEL = "script,style,noscript,svg,textarea,input,button,nav,aside,header,footer,form,[hidden],[aria-hidden='true'],.sr-only,[contenteditable='true'],[role='textbox']";
  const BLOCK_TAGS = new Set(["P", "DIV", "LI", "H1", "H2", "H3", "H4", "H5", "H6", "TR", "PRE", "BLOCKQUOTE", "ARTICLE", "SECTION"]);

  function nodeToText(node) {
    if (!node) return "";
    if (node.nodeType === 3) return node.nodeValue || "";
    if (node.nodeType !== 1) return "";
    if (node.tagName === "BR") return "\n";
    let out = "";
    const kids = node.childNodes;
    for (let i = 0; i < kids.length; i++) {
      out += nodeToText(kids[i]);
    }
    if (BLOCK_TAGS.has(node.tagName) && out && !out.endsWith("\n")) {
      out += "\n";
    }
    return out;
  }

  function extractCleanText(node) {
    if (!node) return "";
    const clone = node.cloneNode(true);
    const junk = clone.querySelectorAll(JUNK_SEL);
    for (let i = 0; i < junk.length; i++) junk[i].remove();
    return nodeToText(clone);
  }

  function normalizeText(s) {
    return (s || "")
      .replace(/\r/g, "")
      .replace(/[ \t]+\n/g, "\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  // 1) CSS Selector 擷取
  let matchedSelector = "";
  let texts = [];
  for (const sel of CFG.msgs) {
    const found = Array.from(document.querySelectorAll(sel));
    if (found.length > 0) {
      const cleaned = found
        .map(n => normalizeText(extractCleanText(n)))
        .filter(t => t.length > 0 && !t.startsWith("[sync#"));
      if (cleaned.length > 0) {
        matchedSelector = sel;
        texts = cleaned;
        break;
      }
    }
  }

  // 2) 錨點備援擷取
  const root = document.querySelector("main") || document.body;
  const fullText = normalizeText(extractCleanText(root));
  const allLines = fullText.split("\n").map(l => l.trim()).filter(Boolean);
  const tailLines = allLines.slice(-8).filter(l => l.length <= 120);

  let anchorText = "";
  if (CFG.anchorStart && CFG.anchorEnd) {
    const sIdx = fullText.lastIndexOf(CFG.anchorStart);
    if (sIdx !== -1) {
      const eIdx = fullText.indexOf(CFG.anchorEnd, sIdx);
      if (eIdx !== -1) {
        const rawReply = fullText.slice(eIdx + CFG.anchorEnd.length).trim();
        const baselineSet = new Set(CFG.baselineTail || []);
        const noiseRe = [
          /^(ChatGPT|Grok|Claude|Gemini).*(mistake|錯誤|important info|核實|accuracy|不準確)/i,
          /^(Ask anything|Ask, create|詢問任何問題|Message ChatGPT|What's on your mind|你想從哪裡著手)/i,
          /^(Think|DeepSearch|Search|Reason|Upgrade|升級|Export)$/i
        ];
        const lines = rawReply.split("\n");
        while (lines.length > 0) {
          const last = lines[lines.length - 1].trim();
          if (!last || baselineSet.has(last) || noiseRe.some(r => r.test(last))) {
            lines.pop();
          } else {
            break;
          }
        }
        anchorText = normalizeText(lines.join("\n"));
      }
    }
  }

  // 3) 檢查生成狀態
  let generating = false;
  for (const sel of CFG.stop) {
    const el = document.querySelector(sel);
    if (el && (el.offsetParent !== null || el.getBoundingClientRect().height > 0)) {
      generating = true;
      break;
    }
  }

  return JSON.stringify({
    count: texts.length,
    last: texts.length ? texts[texts.length - 1] : "",
    matchedSelector,
    anchorText,
    generating,
    tailLines
  });
})();
"""

SEND_PROMPT_JS_TEMPLATE = r"""
(() => {
  const CFG = __CFG__;
  let el = null;
  for (const s of CFG.input) {
    el = document.querySelector(s);
    if (el) break;
  }
  if (!el) return JSON.stringify({ ok: false, error: "找不到輸入框" });

  el.focus();
  if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
    setter.call(el, CFG.payload);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  } else {
    document.execCommand("selectAll", false, null);
    const inserted = document.execCommand("insertText", false, CFG.payload);
    if (!inserted || !(el.innerText || "").trim()) {
      const escaped = CFG.payload
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .split("\n")
        .map(line => `<p>${line || "<br>"}</p>`)
        .join("");
      el.innerHTML = escaped;
      el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: CFG.payload }));
    }
  }

  setTimeout(() => {
    for (const s of CFG.send) {
      const btn = document.querySelector(s);
      if (btn && !btn.disabled && btn.getAttribute("aria-disabled") !== "true") {
        btn.click();
        return;
      }
    }
    el.dispatchEvent(new KeyboardEvent("keydown", {
      key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true
    }));
  }, 450);

  return JSON.stringify({ ok: true });
})();
"""

# 每次啟動隨機產生，只嵌進控制台頁面；所有 /api/* 請求都必須帶上
AUTH_TOKEN = secrets.token_urlsafe(32)

# ===== 全域共享狀態 =====
APPLE_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()

transcript = []  # [{"id": int, "key": str, "sender": str, "text": str, "time": str}]
seen_ids = {k: set() for k in SITES}
introduced = {k: False for k in SITES}
last_sync_meta = {k: {"start": "", "end": "", "baseline": []} for k in SITES}
sync_counter = 0

activity_logs = []
is_running = False
stop_event = threading.Event()


def add_log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with STATE_LOCK:
        activity_logs.append(line)
        if len(activity_logs) > 80:
            del activity_logs[:-80]


def run_js(site_key: str, js_code: str):
    url_pattern = SITES[site_key]["url"]
    with APPLE_LOCK:
        try:
            res = subprocess.run(
                ["osascript", "-", url_pattern, js_code],
                input=APPLESCRIPT,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=12,
            )
        except subprocess.TimeoutExpired:
            return {"_error": f"{SITES[site_key]['name']} 分頁通訊逾時（12 秒）"}
        except Exception as e:
            return {"_error": f"系統執行錯誤：{e}"}

    if res.returncode != 0:
        err = (res.stderr or "").strip()
        if "Apple Events" in err:
            return {"_error": "請在 Chrome 上方選單勾選：檢視(View) → 開發人員(Developer) → 允許來自 Apple Events 的 JavaScript"}
        return {"_error": f"AppleScript 錯誤：{err[:160]}"}

    out = (res.stdout or "").strip()
    if out == "__TAB_NOT_FOUND__":
        return {"_not_found": True}
    try:
        return json.loads(out)
    except Exception:
        return {"_error": f"回傳格式異常：{out[:120]}"}


def get_state(site_key: str, anchor_start: str = "", anchor_end: str = "", baseline_tail=None):
    cfg = SITES[site_key]
    js_cfg = {
        "msgs": cfg["msgs"],
        "stop": cfg["stop"],
        "anchorStart": anchor_start,
        "anchorEnd": anchor_end,
        "baselineTail": baseline_tail or [],
    }
    js = GET_STATE_JS_TEMPLATE.replace("__CFG__", json.dumps(js_cfg, ensure_ascii=True))
    return run_js(site_key, js)


def send_prompt(site_key: str, text: str):
    cfg = SITES[site_key]
    js_cfg = {"input": cfg["input"], "send": cfg["send"], "payload": text}
    js = SEND_PROMPT_JS_TEMPLATE.replace("__CFG__", json.dumps(js_cfg, ensure_ascii=True))
    return run_js(site_key, js)


def clean_reply(site_key: str, text: str) -> str:
    t = (text or "").strip()
    if site_key == "claude":
        t = re.sub(r"^Claude responded:\s*", "", t)
    return t.strip()


def build_delta_payload(site_key: str):
    global sync_counter
    with STATE_LOCK:
        unseen = [m for m in transcript if m["id"] not in seen_ids[site_key]]
        if not unseen:
            return None, [], "", ""
        sync_counter += 1
        cid = sync_counter
        first_time = not introduced[site_key]

    anchor_start = f"[sync#{cid}]"
    anchor_end = f"[/sync#{cid}]"
    lines = [f"[{m['sender']}]: {m['text']}" for m in unseen]
    body = "\n\n".join(lines)

    if first_time:
        header = (
            f"{anchor_start} 你（{SITES[site_key]['name']}）正在參與一場多 AI 專案討論會。"
            "以下用 [名稱] 標示我與其他 AI 的最新發言，請直接回應重點、可指出他人盲點，發言保持精煉：\n\n"
        )
    else:
        header = f"{anchor_start}（你上次發言後的新增內容）\n\n"

    return f"{header}{body}\n\n{anchor_end}", [m["id"] for m in unseen], anchor_start, anchor_end


def record_ai_reply(site_key: str, text: str, via: str = ""):
    cleaned = clean_reply(site_key, text)
    if not cleaned:
        return
    with STATE_LOCK:
        msg_id = len(transcript)
        transcript.append({
            "id": msg_id,
            "key": site_key,
            "sender": SITES[site_key]["name"],
            "text": cleaned,
            "time": datetime.now().strftime("%H:%M"),
        })
        seen_ids[site_key].add(msg_id)
    preview = cleaned.replace("\n", " ")[:60]
    add_log(f"✅ 已收錄 [{SITES[site_key]['name']}] ({via}, {len(cleaned)}字)：{preview}...")


def dispatch_batch(target_keys, stable_sec=4.0, force_stable_sec=15.0, timeout_sec=180.0):
    pending = {}
    for k in target_keys:
        if stop_event.is_set():
            break
        payload, msg_ids, anchor_start, anchor_end = build_delta_payload(k)
        if not payload:
            add_log(f"⏭️ {SITES[k]['name']} 已看過所有發言，略過。")
            continue

        before = get_state(k)
        if before.get("_not_found"):
            add_log(f"❌ 找不到 {SITES[k]['name']} 分頁（{SITES[k]['url']}）")
            continue
        if before.get("_error"):
            add_log(f"❌ {SITES[k]['name']} 讀取失敗：{before['_error']}")
            continue

        res = send_prompt(k, payload)
        if not isinstance(res, dict) or not res.get("ok"):
            add_log(f"❌ {SITES[k]['name']} 送出失敗：{res}")
            continue

        with STATE_LOCK:
            seen_ids[k].update(msg_ids)
            introduced[k] = True
            baseline_tail = before.get("tailLines", [])
            last_sync_meta[k] = {"start": anchor_start, "end": anchor_end, "baseline": baseline_tail}

        pending[k] = {
            "before_count": before.get("count", 0),
            "before_last": before.get("last", ""),
            "anchor_start": anchor_start,
            "anchor_end": anchor_end,
            "baseline_tail": baseline_tail,
            "last_text": "",
            "last_via": "",
            "stable_since": None,
            "got_new": False,
        }
        add_log(f"📤 已同步 {len(msg_ids)} 則新發言給 {SITES[k]['name']}")

    if not pending:
        return

    start = time.time()
    while pending and (time.time() - start) < timeout_sec:
        if stop_event.is_set():
            add_log("⚠️ 已手動停止等待，收錄目前已生成的內容...")
            break
        time.sleep(1.5)
        for k in list(pending.keys()):
            if stop_event.is_set():
                break
            p = pending[k]
            st = get_state(k, p["anchor_start"], p["anchor_end"], p["baseline_tail"])
            if not isinstance(st, dict) or st.get("_error") or st.get("_not_found"):
                continue

            sel_is_new = (st.get("count", 0) > p["before_count"]) or (bool(st.get("last")) and st.get("last") != p["before_last"])
            anc_text = (st.get("anchorText") or "").strip()

            cur_text = ""
            via = ""
            if sel_is_new and st.get("last"):
                cur_text = st["last"]
                via = "css"
            elif anc_text:
                cur_text = anc_text
                via = "anchor"

            if cur_text:
                p["got_new"] = True
                p["last_via"] = via
                if cur_text != p["last_text"]:
                    p["last_text"] = cur_text
                    p["stable_since"] = time.time()
                else:
                    elapsed = time.time() - (p["stable_since"] or time.time())
                    done_normal = (not st.get("generating")) and elapsed >= stable_sec
                    done_forced = elapsed >= force_stable_sec and len(cur_text) >= 15
                    if done_normal or done_forced:
                        record_ai_reply(k, cur_text, via)
                        del pending[k]

    for k, p in pending.items():
        if p["got_new"] and p["last_text"]:
            record_ai_reply(k, p["last_text"], p["last_via"] + "-partial")
        else:
            add_log(f"⚠️ {SITES[k]['name']} 未偵測到新回覆，可點「補抓」或「貼上剪貼簿」。")


def worker_run(mode: str, targets: list, user_msg: str):
    global is_running
    try:
        if user_msg:
            with STATE_LOCK:
                transcript.append({
                    "id": len(transcript),
                    "key": "user",
                    "sender": "我",
                    "text": user_msg,
                    "time": datetime.now().strftime("%H:%M"),
                })
            add_log(f"💬 我：{user_msg.replace(chr(10), ' ')[:50]}")

        if mode == "relay":
            for k in targets:
                if stop_event.is_set():
                    break
                dispatch_batch([k])
        else:
            dispatch_batch(targets)
    except Exception as e:
        add_log(f"❌ 背景任務異常：{e}")
    finally:
        with STATE_LOCK:
            is_running = False
            stop_event.clear()
        add_log("🏁 本輪處理完畢。")


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>4-AI Chrome 圓桌控制台 v3</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang TC", "Noto Sans TC", sans-serif; background: #f5f6f8; color: #1f2937; height: 100vh; display: flex; flex-direction: column; }
  header { background: #fff; border-bottom: 1px solid #e5e7eb; padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  header h1 { margin: 0; font-size: 16px; }
  .pill { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: #f3f4f6; color: #4b5563; }
  .pill.run { background: #fef3c7; color: #92400e; }
  .top-btns { display: flex; gap: 6px; flex-wrap: wrap; }
  .layout { flex: 1; display: flex; min-height: 0; }
  .chat { flex: 1; overflow-y: auto; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  .logs { width: 320px; background: #111827; color: #e5e7eb; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; padding: 10px 12px; overflow-y: auto; line-height: 1.55; white-space: pre-wrap; }
  .msg { background: #fff; border: 1px solid #e5e7eb; border-left: 4px solid #6b7280; border-radius: 8px; padding: 10px 12px; font-size: 13.5px; line-height: 1.6; white-space: pre-wrap; }
  .msg.user { background: #eef2ff; border-left-color: #4f46e5; }
  .msg.claude { border-left-color: #d97706; }
  .msg.grok { border-left-color: #111827; }
  .msg.chatgpt { border-left-color: #059669; }
  .msg.gemini { border-left-color: #2563eb; }
  .msg-hd { font-weight: 700; font-size: 12.5px; margin-bottom: 4px; display: flex; justify-content: space-between; color: #374151; }
  .composer { background: #fff; border-top: 1px solid #e5e7eb; padding: 10px 16px; display: flex; flex-direction: column; gap: 8px; }
  textarea { width: 100%; min-height: 70px; max-height: 180px; padding: 9px 10px; border: 1px solid #d1d5db; border-radius: 8px; font-size: 14px; font-family: inherit; resize: vertical; }
  .row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  button { padding: 6px 11px; border: 1px solid #d1d5db; background: #fff; border-radius: 7px; font-size: 13px; cursor: pointer; }
  button:hover:not(:disabled) { background: #f3f4f6; }
  button:disabled { opacity: 0.45; cursor: not-allowed; }
  button.primary { background: #1f2937; color: #fff; border-color: #1f2937; }
  button.primary:hover:not(:disabled) { background: #111827; }
  button.relay { background: #eef2ff; color: #3730a3; border-color: #c7d2fe; }
  button.stop { background: #fef2f2; color: #b91c1c; border-color: #fecaca; margin-left: auto; }
  .small-bar { font-size: 12px; color: #6b7280; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
  .small-bar button { font-size: 12px; padding: 4px 8px; }
  @media (max-width: 820px) { .layout { flex-direction: column; } .logs { width: 100%; height: 150px; } }
</style>
</head>
<body>
<header>
  <div style="display:flex;align-items:center;gap:10px;">
    <h1>4-AI Chrome 圓桌控制台 v3</h1>
    <span class="pill" id="statusPill">待機中</span>
  </div>
  <div class="top-btns">
    <button onclick="doDebug()">檢查連線 / Debug</button>
    <button onclick="doExport()">匯出 .md</button>
    <button onclick="doClear()">清空紀錄</button>
  </div>
</header>

<div class="layout">
  <div class="chat" id="chatBox"></div>
  <div class="logs" id="logBox">等待指令...</div>
</div>

<div class="composer">
  <textarea id="msgInput" placeholder="在這裡安心輸入中文（支援換行與貼上，Cmd+Enter 預設觸發 @All）。留白直接點某位 AI 可把其他人的新發言同步給它..."></textarea>
  <div class="row">
    <button class="primary act" onclick="send('all',['claude','grok','chatgpt','gemini'])">@All 同步送出</button>
    <button class="relay act" onclick="send('relay',['claude','grok','chatgpt','gemini'])">@Relay 依序接力</button>
    <button class="act" onclick="send('single',['claude'])">@Claude</button>
    <button class="act" onclick="send('single',['grok'])">@Grok</button>
    <button class="act" onclick="send('single',['chatgpt'])">@ChatGPT</button>
    <button class="act" onclick="send('single',['gemini'])">@Gemini</button>
    <button class="stop" id="btnStop" onclick="doStop()" disabled>停止並收錄</button>
  </div>
  <div class="small-bar">
    <span>補抓剛回完的視窗：</span>
    <button class="act" onclick="doGrab('claude')">補抓 Claude</button>
    <button class="act" onclick="doGrab('grok')">補抓 Grok</button>
    <button class="act" onclick="doGrab('chatgpt')">補抓 ChatGPT</button>
    <button class="act" onclick="doGrab('gemini')">補抓 Gemini</button>
    <span style="margin-left:6px;">| 若抓不到（先 Cmd+C）：</span>
    <button class="act" onclick="doPaste('grok')">貼上 Grok</button>
    <button class="act" onclick="doPaste('chatgpt')">貼上 ChatGPT</button>
  </div>
</div>

<script>
const AUTH_TOKEN = "__AUTH_TOKEN__";
let lastCount = -1;
let lastLogLen = -1;

function esc(s) {
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

async function api(path, body) {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Auth-Token": AUTH_TOKEN },
    body: body ? JSON.stringify(body) : undefined
  });
  if (res.status === 403) {
    // 程式重新啟動後，舊頁面的 token 會失效
    const pill = document.getElementById("statusPill");
    pill.textContent = "連線已失效，請重新整理頁面";
    pill.className = "pill run";
    throw new Error("forbidden");
  }
  return res.json();
}

async function send(mode, targets) {
  const box = document.getElementById("msgInput");
  const text = box.value.trim();
  const res = await api("/api/send", { mode, targets, text });
  if (res.ok) box.value = "";
  else alert(res.error || "送出失敗");
  poll();
}

async function doStop() { await api("/api/stop", {}); poll(); }
async function doDebug() { await api("/api/debug", {}); poll(); }
async function doGrab(k) { await api("/api/grab", { target: k }); poll(); }
async function doPaste(k) { await api("/api/paste", { target: k }); poll(); }
async function doExport() {
  const res = await api("/api/export", {});
  alert(res.file ? `已匯出至程式資料夾：${res.file}` : (res.error || "匯出失敗"));
}
async function doClear() {
  if (!confirm("確定清空目前會議紀錄？")) return;
  await api("/api/clear", {});
  lastCount = -1;
  poll();
}

async function poll() {
  try {
    const data = await api("/api/state");
    const pill = document.getElementById("statusPill");
    pill.textContent = data.running ? "同步 / 等待回覆中..." : "待機中";
    pill.className = "pill" + (data.running ? " run" : "");
    document.querySelectorAll(".act").forEach(b => b.disabled = data.running);
    document.getElementById("btnStop").disabled = !data.running;

    if (data.transcript.length !== lastCount) {
      lastCount = data.transcript.length;
      const chat = document.getElementById("chatBox");
      if (data.transcript.length === 0) {
        chat.innerHTML = '<div style="color:#6b7280;margin:auto;text-align:center;font-size:14px;">先點右上角「檢查連線 / Debug」確認 4 個視窗都在線，再輸入你的開場白。</div>';
      } else {
        chat.innerHTML = data.transcript.map(m => `
          <div class="msg ${esc(m.key)}">
            <div class="msg-hd"><span>${esc(m.sender)}</span><span>${esc(m.time)}</span></div>
            <div>${esc(m.text)}</div>
          </div>
        `).join("");
        chat.scrollTop = chat.scrollHeight;
      }
    }

    if (data.logs.length !== lastLogLen) {
      lastLogLen = data.logs.length;
      const lb = document.getElementById("logBox");
      lb.textContent = data.logs.join("\n") || "等待指令...";
      lb.scrollTop = lb.scrollHeight;
    }
  } catch (e) {}
}

document.getElementById("msgInput").addEventListener("keydown", e => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    send("all", ["claude", "grok", "chatgpt", "gemini"]);
  }
});

setInterval(poll, 1000);
poll();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _is_allowed(self):
        """只接受控制台自己頁面送來的請求，防止惡意網頁的 CSRF 與 DNS Rebinding。"""
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host", "").lower()
        if host not in hosts:
            return False
        if not self.path.startswith("/api/"):
            return True

        # 同源 GET 不一定會帶 Origin；POST 一定會帶
        origin = self.headers.get("Origin")
        if origin is None:
            if self.command == "POST":
                return False
        elif origin.lower() != f"http://{host}":
            return False

        token = self.headers.get("X-Auth-Token", "")
        return secrets.compare_digest(token.encode("utf-8"), AUTH_TOKEN.encode("utf-8"))

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8", errors="replace"))

    def do_GET(self):
        if not self._is_allowed():
            return self._json({"ok": False, "error": "forbidden"}, 403)
        if self.path == "/" or self.path.startswith("/?"):
            raw = HTML_PAGE.replace("__AUTH_TOKEN__", AUTH_TOKEN).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif self.path == "/api/state":
            with STATE_LOCK:
                self._json({
                    "running": is_running,
                    "transcript": list(transcript),
                    "logs": list(activity_logs),
                })
        else:
            self.send_error(404)

    def do_POST(self):
        global is_running
        if not self._is_allowed():
            return self._json({"ok": False, "error": "forbidden"}, 403)
        body = self._read_body()

        if self.path == "/api/send":
            with STATE_LOCK:
                if is_running:
                    return self._json({"ok": False, "error": "上一輪仍在執行中，請稍候或按停止。"})
                is_running = True
                stop_event.clear()
            mode = body.get("mode", "all")
            targets = [t for t in body.get("targets", []) if t in SITES]
            text = (body.get("text") or "").strip()
            threading.Thread(target=worker_run, args=(mode, targets, text), daemon=True).start()
            return self._json({"ok": True})

        if self.path == "/api/stop":
            stop_event.set()
            return self._json({"ok": True})

        if self.path == "/api/debug":
            def run_dbg():
                add_log("--- 連線 / Debug 檢查 ---")
                for k, cfg in SITES.items():
                    meta = last_sync_meta[k]
                    st = get_state(k, meta["start"], meta["end"], meta["baseline"])
                    if st.get("_not_found"):
                        add_log(f"❌ {cfg['name']}: 找不到分頁")
                    elif st.get("_error"):
                        add_log(f"❌ {cfg['name']}: {st['_error']}")
                    else:
                        p1 = (st.get("last") or "").replace("\n", " ")[:40]
                        p2 = (st.get("anchorText") or "").replace("\n", " ")[:40]
                        add_log(f"✅ {cfg['name']} | gen={st.get('generating')} | css({st.get('count')})={p1 or '(空)'} | anc={p2 or '(空)'}")
            threading.Thread(target=run_dbg, daemon=True).start()
            return self._json({"ok": True})

        if self.path == "/api/grab":
            k = body.get("target", "")
            if k in SITES:
                def run_grab():
                    meta = last_sync_meta[k]
                    st = get_state(k, meta["start"], meta["end"], meta["baseline"])
                    text = (st.get("anchorText") or st.get("last") or "").strip() if isinstance(st, dict) else ""
                    if text:
                        record_ai_reply(k, text, "grab")
                    else:
                        add_log(f"⚠️ {SITES[k]['name']} 補抓為空，可先在網頁 Cmd+C 再按「貼上」。")
                threading.Thread(target=run_grab, daemon=True).start()
            return self._json({"ok": True})

        if self.path == "/api/paste":
            k = body.get("target", "")
            if k in SITES:
                res = subprocess.run(["pbpaste"], text=True, encoding="utf-8", errors="replace", capture_output=True)
                text = (res.stdout or "").strip()
                if text:
                    record_ai_reply(k, text, "paste")
                else:
                    add_log("⚠️ 剪貼簿是空的。")
            return self._json({"ok": True})

        if self.path == "/api/export":
            fname = f"meeting_log_{datetime.now().strftime('%Y%m%d_%H%M')}.md"
            with STATE_LOCK:
                rows = list(transcript)
            with open(fname, "w", encoding="utf-8") as f:
                for m in rows:
                    f.write(f"### {m['sender']} ({m['time']})\n\n{m['text']}\n\n---\n\n")
            add_log(f"💾 已匯出至 {fname}")
            return self._json({"ok": True, "file": fname})

        if self.path == "/api/clear":
            with STATE_LOCK:
                transcript.clear()
                for k in SITES:
                    seen_ids[k].clear()
                    introduced[k] = False
                    last_sync_meta[k] = {"start": "", "end": "", "baseline": []}
            add_log("🧹 已清空會議紀錄。")
            return self._json({"ok": True})

        self.send_error(404)


def main():
    port = 8765
    server = None
    for p in range(8765, 8775):
        try:
            ThreadingHTTPServer.allow_reuse_address = True
            server = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if server is None:
        print("找不到可用連接埠（8765~8774）")
        return

    url = f"http://127.0.0.1:{port}"
    add_log(f"🚀 控制台已啟動：{url}（關閉請按 Ctrl+C）")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已結束程式。")


if __name__ == "__main__":
    main()
