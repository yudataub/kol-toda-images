# -*- coding: utf-8 -*-
"""שואלים את בוט ספריית התמונות מהמחשב (בקשת המשתמש 7.12.2026: "שגם Claude ישתמש בו בכל פעם שצריך תמונה לחידונים").
    python ask_images.py "ילד מברך על תפוח בראש השנה, לחידון לילדים"
    python ask_images.py "..." --json        # רק המזהים שנבחרו (לסקריפטים)
השיחה עוברת דרך kol-bot /images (Claude בשרת), והכלים רצים כאן על tags.json (find_images.search, עם he_desc).
בסוף: התשובה, רשימת המזהים, וגיליון תמונות (sheets/…jpg) – פותחים אותו ובוחרים בעין, ואז pick.py."""
import argparse, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import find_images as F  # noqa: E402

API = "https://kol-bot.kol-bot.workers.dev/images"
_items = _tags = _review = _lex = None


def load():
    global _items, _tags, _review, _lex
    if _items is None:
        _items, _tags, _review, _lex = F.load("items.json", []), F.load("tags.json", {}), F.load("review.json", {}), F.load("lexicon.json", {})


def rec(it):
    t = _tags.get(it["id"], {})
    r = {"id": it["id"], "title": t.get("he_title") or it.get("en", "")[:80], "tags": t.get("he_tags", []),
         "topic": " › ".join(it.get("topic", [])[1:]), "kind": it["kind"]}
    if t.get("he_desc"):
        r["desc"] = t["he_desc"]
    if t.get("women"):
        r["women"] = True
    if t.get("has"):
        r["has"] = t["has"]
    return r


def tool(name, inp):
    load()
    if name == "search_images":
        kind = {"panel": "panel", "any": "any"}.get(inp.get("kind"), "scene")
        n = max(1, min(24, int(inp.get("n") or 16)))
        found = F.search(inp.get("query", ""), n * 2, kind, lex=_lex, items=_items, tags=_tags, review=_review,
                         women=not inp.get("no_women"))
        out = [rec(it) for _, it in found if not (inp.get("no_text") and "text" in _tags.get(it["id"], {}).get("has", []))]
        return {"images": out[:n]}
    if name == "image_info":
        it = next((x for x in _items if x["id"] == inp.get("id")), None)
        return rec(it) | {"english": it.get("en", "")} if it else {"error": "אין תמונה כזו"}
    return {"error": "unknown tool"}


def call(messages):
    req = urllib.request.Request(API, data=json.dumps({"messages": messages}).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "User-Agent": "image-library-cli"})
    blocks, js, stop = {}, {}, None
    with urllib.request.urlopen(req, timeout=180) as r:
        if "event-stream" not in r.headers.get("Content-Type", ""):
            raise SystemExit("שגיאה מהשרת: " + r.read().decode("utf-8", "replace")[:300])
        for raw in r:
            line = raw.decode("utf-8").strip()
            if not line.startswith("data: "):
                continue
            ev = json.loads(line[6:])
            t = ev.get("type")
            if t == "kt_error":
                raise SystemExit("שגיאה מהבוט: " + ev.get("error", ""))
            if t == "content_block_start":
                blocks[ev["index"]] = dict(ev["content_block"])
                if blocks[ev["index"]]["type"] == "tool_use":
                    js[ev["index"]] = ""
            elif t == "content_block_delta":
                b, d = blocks[ev["index"]], ev["delta"]
                if d["type"] == "text_delta":
                    b["text"] = b.get("text", "") + d["text"]
                elif d["type"] == "input_json_delta":
                    js[ev["index"]] += d["partial_json"]
                elif d["type"] == "thinking_delta":
                    b["thinking"] = b.get("thinking", "") + d["thinking"]
                elif d["type"] == "signature_delta":
                    b["signature"] = d["signature"]
            elif t == "content_block_stop" and ev["index"] in js:
                try:
                    blocks[ev["index"]]["input"] = json.loads(js[ev["index"]] or "{}")
                except ValueError:
                    blocks[ev["index"]]["input"] = {}
            elif t == "message_delta":
                stop = ev["delta"].get("stop_reason")
    return [blocks[k] for k in sorted(blocks)], stop


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    msgs = [{"role": "user", "content": a.question}]
    for _ in range(10):
        content, stop = call(msgs)
        msgs.append({"role": "assistant", "content": content})
        uses = [b for b in content if b["type"] == "tool_use"]
        if stop != "tool_use" or not uses:
            break
        for u in uses:
            print("🔎", u["name"], json.dumps(u.get("input", {}), ensure_ascii=False), file=sys.stderr)
        msgs.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": u["id"],
                                                  "content": json.dumps(tool(u["name"], u.get("input", {})), ensure_ascii=False)} for u in uses]})
    text = "\n".join(b.get("text", "") for b in msgs[-1]["content"] if b["type"] == "text").strip()
    ids = list(dict.fromkeys(re.findall(r"\(img:([^)\s]+)\)", text)))
    if a.json:
        print(json.dumps({"answer": text, "ids": ids}, ensure_ascii=False, indent=1))
        return
    print(text)
    load()
    found = [(0, it) for i in ids for it in [next((x for x in _items if x["id"] == i), None)] if it]
    if found:
        print("\nמזהים:", " ".join(ids))
        print("גיליון:", F.sheet(found, a.question[:30]))


if __name__ == "__main__":
    main()
