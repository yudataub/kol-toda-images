# -*- coding: utf-8 -*-
"""תיאור מפורט (he_desc) לתמונות הישנות שיש להן רק כותרת ותגיות (בקשת המשתמש 7.12.2026: "תיאור מלא מלא מלא… שיהיה קל לבוט למצוא").
    python desc_batch.py make            # גיליונות data/descjobs/d-NNNN.(jpg|json) – סצנות ולוחות בגלריה בלי he_desc (בלי תמונות שלושה לוחות)
    python desc_batch.py list            # גיליונות שעוד אין להם פלט תקין ב-data/descparts
    python desc_batch.py check <שם> ...
    python desc_batch.py merge           # he_desc (+women/has) -> tags.json; תמונת שלושה לוחות מקבלת תיאור מחובר משלושת הלוחות שלה
סוכן: DESC_TASK.md."""
import glob, json, os, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data")
DJ, DP = os.path.join(D, "descjobs"), os.path.join(D, "descparts")
NIK = re.compile(r"[֑-ׇ]")
OUT = {"church", "dome"}
HAS = {"text", "statue", "other"}


def jl(p, default=None):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def todo_ids():
    items = jl(os.path.join(D, "items.json"))
    tags, rev = jl(os.path.join(D, "tags.json"), {}), jl(os.path.join(D, "review.json"), {})
    out = []
    for it in items:
        i = it["id"]
        st = rev.get(i, {}).get("status")
        if st == "bad" or (not it.get("reviewed") and st != "ok"):
            continue
        if it["kind"] == "triptych" or tags.get(i, {}).get("he_desc"):
            continue
        f = it["files"]
        if not ((f.get("clean") and os.path.exists(f["clean"])) or os.path.exists(f.get("master", ""))):
            continue
        out.append(it)
    return out, tags


def make():
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(DJ, exist_ok=True)
    done = set()
    for f in glob.glob(os.path.join(DJ, "d-*.json")):
        done.update(r["id"] for r in jl(f))
    its, tags = todo_ids()
    its = [it for it in its if it["id"] not in done]
    groups = defaultdict(list)
    for it in its:
        groups["p" if it["kind"] == "panel" else "s"].append(it)
    font = ImageFont.truetype("arialbd.ttf", 20)
    k0 = len(glob.glob(os.path.join(DJ, "d-*.json")))
    made = 0
    for kind, rows in sorted(groups.items()):
        cols, cw, ch = (6, 256, 450) if kind == "p" else (3, 512, 343)
        nrows = 12 // cols
        for b in range(0, len(rows), 12):
            name = "d-%04d" % (k0 + made + 1)
            sheet = Image.new("RGB", (cols * cw, nrows * (ch + 26)), "white")
            dr = ImageDraw.Draw(sheet)
            job = []
            for k, it in enumerate(rows[b:b + 12]):
                f = it["files"]
                src = f.get("clean") if f.get("clean") and os.path.exists(f["clean"]) else f["master"]
                try:
                    im = Image.open(src).convert("RGB")
                except Exception:
                    continue
                if it.get("crop"):
                    im = im.crop(tuple(it["crop"]))
                im.thumbnail((cw - 4, ch))
                x, y = (k % cols) * cw, (k // cols) * (ch + 26)
                dr.rectangle([x, y, x + cw - 1, y + 25], fill="black")
                dr.text((x + 8, y + 2), str(k + 1), fill="yellow", font=font)
                sheet.paste(im, (x + (cw - im.width) // 2, y + 26))
                t = tags.get(it["id"], {})
                job.append({"n": k + 1, "id": it["id"], "title": t.get("he_title", ""), "tags": t.get("he_tags", []),
                            "topic": " › ".join(it.get("topic", [])[1:]), "en": it.get("en", "")[:200]})
            sheet.save(os.path.join(DJ, name + ".jpg"), quality=86)
            json.dump(job, open(os.path.join(DJ, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            made += 1
    print("sheets made:", made, "| items:", len(its))


def check(k):
    job = [r["id"] for r in jl(os.path.join(DJ, k + ".json"))]
    try:
        part = jl(os.path.join(DP, k + ".json"))
    except Exception as e:
        return ["JSON לא תקין: %s" % e]
    if not isinstance(part, dict):
        return ["אין קובץ פלט"]
    err = []
    for i in job:
        t = part.get(i)
        if not isinstance(t, dict):
            err.append("חסר: " + i); continue
        fl = t.get("flags", [])
        if not isinstance(fl, list) or set(fl) - (OUT | HAS | {"women"}):
            err.append("flags: %s %s" % (i, fl)); continue
        if set(fl) & OUT:
            if not t.get("note"):
                err.append("צלב/כיפה בלי note: " + i)
            continue
        de = t.get("he_desc", "")
        if not isinstance(de, str) or NIK.search(de) or not (35 <= len(de.split()) <= 140):
            err.append("he_desc (35-140 מילים, בלי ניקוד): %s (%d מילים)" % (i, len(str(de).split())))
    if set(part) - set(job):
        err.append("מזהים מיותרים")
    return err


def names(todo=True):
    out = []
    for f in sorted(glob.glob(os.path.join(DJ, "d-*.json"))):
        k = os.path.basename(f)[:-5]
        if todo and os.path.exists(os.path.join(DP, k + ".json")) and not check(k):
            continue
        out.append(k)
    return out


def merge():
    tp, rp = os.path.join(D, "tags.json"), os.path.join(D, "review.json")
    tags, rev = jl(tp, {}), jl(rp, {})
    ok = out = 0
    for f in sorted(glob.glob(os.path.join(DP, "d-*.json"))):
        k = os.path.basename(f)[:-5]
        if check(k):
            continue
        for i, t in jl(f).items():
            fl = t.get("flags") or []
            if set(fl) & OUT:
                if rev.get(i, {}).get("by") != "user":
                    rev[i] = {"status": "bad", "flags": fl, "note": t.get("note", ""), "by": "agent-desc"}
                    tags.pop(i, None); out += 1
                continue
            tg = tags.setdefault(i, {})
            tg["he_desc"] = t["he_desc"]
            if t.get("he_title"):
                tg["he_title"] = t["he_title"]
            if "women" in fl:
                tg["women"] = True
            h = sorted(set(tg.get("has", [])) | (set(fl) & HAS))
            if h:
                tg["has"] = h
            ok += 1
    # תמונת שלושה לוחות: התיאור = שלושת תיאורי הלוחות שלה (מימין לשמאל), כשלכולם יש תיאור
    items = jl(os.path.join(D, "items.json"))
    panels = defaultdict(dict)
    for it in items:
        if it["kind"] == "panel":
            m = re.match(r"(.+)/p(\d)$", it["id"])
            if m:
                panels[m.group(1)][int(m.group(2))] = it["id"]
    tri = 0
    for it in items:
        if it["kind"] != "triptych" or tags.get(it["id"], {}).get("he_desc"):
            continue
        ps = panels.get(it["id"], {})
        ds = [tags.get(ps.get(j), {}).get("he_desc") for j in range(3)]
        if len(ps) == 3 and all(ds):
            tg = tags.setdefault(it["id"], {})
            tg["he_desc"] = "שלושה לוחות. בימין: " + ds[0] + " באמצע: " + ds[1] + " בשמאל: " + ds[2]
            if any(tags.get(ps[j], {}).get("women") for j in range(3)):
                tg["women"] = True
            h = sorted(set().union(*[set(tags.get(ps[j], {}).get("has", [])) for j in range(3)]))
            if h:
                tg["has"] = h
            tri += 1
    json.dump(tags, open(tp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(rev, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("desc merged:", ok, "| out (cross/dome):", out, "| triptychs composed:", tri)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["make"]:
        make()
    elif a[:1] == ["list"]:
        print("\n".join(names(True)))
    elif a[:1] == ["check"]:
        bad = 0
        for k in a[1:]:
            e = check(k); print(k + ":", "OK" if not e else "\n  " + "\n  ".join(e[:20])); bad += bool(e)
        sys.exit(1 if bad else 0)
    elif a[:1] == ["merge"]:
        merge()
    else:
        print(__doc__)
