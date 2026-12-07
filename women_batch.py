# -*- coding: utf-8 -*-
"""תמונות שיש בהן נשים – חוזרות לגלריה עם סימון (החלטת המשתמש 7.12.2026: "אין צורך להוציא נשים – רק שהבוט ידע לציין את זה").
    python women_batch.py check <שם> ...   # בדיקת data/visionparts/w-women-NNN.json
    python women_batch.py merge            # -> tags.json עם "women": true, review.json status ok + flags ["women"] (by: user)
בתיוג כאן מותר לכתוב אישה/נשים בתיאור. בשימוש לאתרים (find_images.py) הן מוסתרות בלי --women."""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data")
VJ, VP = os.path.join(D, "visionjobs"), os.path.join(D, "visionparts")
NIK = re.compile(r"[֑-ׇ]")
FLAGS = {"text", "church", "statue", "dome", "other"}


def jl(p):
    return json.load(open(p, encoding="utf-8"))


def check(k):
    job = [r["id"] for r in jl(os.path.join(VJ, k + ".json"))]
    p = os.path.join(VP, k + ".json")
    if not os.path.exists(p):
        return ["אין קובץ פלט"]
    try:
        part = jl(p)
    except Exception as e:
        return ["JSON לא תקין: %s" % e]
    err = []
    for i in job:
        t = part.get(i)
        if not isinstance(t, dict):
            err.append("חסר: " + i); continue
        fl = t.get("flags", [])
        if not isinstance(fl, list) or set(fl) - FLAGS:
            err.append("flags (רק text/church/statue/dome/other): %s %s" % (i, fl)); continue
        if fl:
            if not t.get("note"):
                err.append("מסומן בלי note: " + i)
            continue
        ti, tg, de = t.get("he_title", ""), t.get("he_tags", []), t.get("he_desc", "")
        if not ti or NIK.search(ti) or len(ti.split()) > 14:
            err.append("כותרת: %s | %s" % (i, ti))
        if not isinstance(tg, list) or not (6 <= len(tg) <= 12) or any(NIK.search(x) or len(x.split()) > 3 for x in tg):
            err.append("תגיות: %s | %s" % (i, tg))
        if not isinstance(de, str) or NIK.search(de) or not (20 <= len(de.split()) <= 90):
            err.append("he_desc (20-90 מילים): %s" % i)
    if set(part) - set(job):
        err.append("מזהים מיותרים")
    return err


def merge():
    tags, rev = jl(os.path.join(D, "tags.json")), jl(os.path.join(D, "review.json"))
    ok = bad = 0
    for f in sorted(glob.glob(os.path.join(VP, "w-women-*.json"))):
        k = os.path.basename(f)[:-5]
        if check(k):
            print("skip (invalid):", k); continue
        for i, t in jl(f).items():
            if t.get("flags"):   # יש בה גם בעיה אחרת – נשארת בחוץ
                rev[i] = {"status": "bad", "flags": ["women"] + t["flags"], "note": t.get("note", ""), "by": "agent-vision"}
                tags.pop(i, None); bad += 1
            else:
                tags[i] = {"he_title": t["he_title"], "he_tags": t["he_tags"], "he_desc": t["he_desc"], "women": True}
                rev[i] = {"status": "ok", "flags": ["women"], "note": "יש נשים – הוחזר בהחלטת המשתמש 7.12", "by": "user"}
                ok += 1
    json.dump(tags, open(os.path.join(D, "tags.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(rev, open(os.path.join(D, "review.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("returned with women flag:", ok, "| still out (other problem):", bad)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["check"]:
        bad = 0
        for k in a[1:]:
            e = check(k); print(k + ":", "OK" if not e else "\n  " + "\n  ".join(e[:20])); bad += bool(e)
        sys.exit(1 if bad else 0)
    elif a[:1] == ["merge"]:
        merge()
    else:
        print(__doc__)
