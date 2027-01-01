#!/usr/bin/env python3
"""Weekly crawl: read 7-seat SUV ads, score them, write the report data.

Usage: python3 crawler/crawl.py <out_dir> <state_file> [max_price]
Writes <out_dir>/report.json (plain, never committed) and updates <state_file>
(hashed ad ids with the date each was first seen, so "New" works week to week).
"""
import hashlib, json, os, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sources, score, algeria, warranty

out_dir, state_file = Path(sys.argv[1]), Path(sys.argv[2])
MAX_PRICE = int(sys.argv[3]) if len(sys.argv) > 3 else 1_500_000
PER_BRAND, TOP = 2, 10
out_dir.mkdir(parents=True, exist_ok=True)
today = date.today()
state = json.loads(state_file.read_text()) if state_file.exists() else {}
baseline = not state  # first run: only real listing dates count as new
key = lambda d: hashlib.sha256(f"cars:sauto:{d['id']}".encode()).hexdigest()[:16]

errors = []
try:
    raw = sources.search(MAX_PRICE)
except Exception as e:
    raw, errors = [], [f"Sauto: {e}"]
by_id = {r["id"]: r for r in raw}
ads = [score.basic(r) for r in raw]
known = set(state)  # ads seen on an earlier run
for d in ads:
    state.setdefault(key(d), today.isoformat())

market = score.Market(ads, today)

# The same car is often listed twice (dealer + its group site): keep one.
seen, uniq = set(), []
for d in ads:
    sig = (d["make"], d["model"], d["year"], d["km"] // 100, (d["price"] or 0) // 1000)
    if sig not in seen:
        seen.add(sig)
        uniq.append(d)
cands = [d for d in uniq if score.prefilter(d)]
print(f"ads {len(ads)}, unique {len(uniq)}, pass limits {len(cands)}")

# Detail pages (equipment, drive, real seat count) only for the most promising cars:
# the best 280 on price, reliability and condition, plus up to 150 more from your brands.
quick = sorted(cands, key=lambda d: -score.judge(d, market)["score"])
pick_ids = [d["id"] for d in quick[:280]]
pick_ids += [d["id"] for d in quick[280:] if d["make"] in score.YOUR_BRANDS][:150]
cars = {d["id"]: d for d in cands}
print("reading detail pages:", len(pick_ids))

rows = []
for i in pick_ids:
    d = cars[i]
    det = sources.detail(i)
    if not det or det.get("status") not in (None, "active"):
        continue
    cond = (det.get("condition_cb") or {}).get("name")
    if (det.get("capacity") or 0) < 7 or cond in ("Havarované", "Nepojízdné"):
        continue  # not really 7 seats, or a crashed / non-running car
    eq = {e["name"] for e in det.get("equipment_cb") or []}
    drive = "4x4" if (det.get("drive_cb") or {}).get("name") == "4x4" else (det.get("drive_cb") or {}).get("name")
    d.update(power=det.get("engine_power"), engine_cc=det.get("engine_volume"), condition=score.CONDITION.get(cond, "Used"),
             service_book=bool(det.get("service_book")),
             cz_car=(det.get("country_of_origin_cb") or {}).get("name") == "Česká republika",
             url=sources.ad_url(by_id[i]), images=sources.image_urls(det) or sources.image_urls(by_id[i]))
    # Warranty runs from first registration; a new car's starts when you buy it.
    reg = today.isoformat()[:7] if d["condition"] == "New car" else (by_id[i].get("in_operation_date") or "")[:7]
    d["warranty"], d["warranty_extra"] = warranty.both(d["make"], reg, d["km"], d["year"], det.get("description"), eq, today, d["fuel"])
    j = score.judge(d, market, eq, drive)
    first = state[key(d)]
    published = d["published"]
    # New = listed in the last 7 days, or not there on the last run (and first seen in the last 7 days).
    new = ((published and (today - date.fromisoformat(published)).days <= 7)
           or (not baseline and key(d) not in known) or (not baseline and (today - date.fromisoformat(first)).days <= 7 and first > min(state.values())))
    t, sub = score.title_en(d)
    d.update(j, title=t, subtitle=sub, why=score.why(d, j), first_seen=first, new=bool(new),
             dream=(d["make"], d["model"]) in score.DREAM_MODELS, yours=d["make"] in score.YOUR_BRANDS,
             wish_all=[w[0] for w in score.WISH])
    for k in ("by_agreement", "trim", "drive"):
        d.pop(k, None)
    d["drive"] = "4x4" if drive == "4x4" else "2WD"
    rows.append(d)

rows.sort(key=lambda r: -r["score"])

# Third list: compact petrol automatic SUV for Algeria (see crawler/algeria.py).
try:
    alg_rows, alg_aids, alg_keys = algeria.run(MAX_PRICE, today, state, key, baseline, known)
except Exception as e:
    alg_rows, alg_aids, alg_keys = [], [], set()
    errors.append(f"Algeria list: {e}")
    print("algeria failed:", e)

active = {key(d) for d in ads} | alg_keys
state = {k: v for k, v in state.items() if k in active}  # forget ads that are gone
state_file.write_text(json.dumps(state, indent=0, sort_keys=True))


def top(rows):
    """Best 10 with at most 2 per brand. Suspiciously cheap cars never make the top 10."""
    out, per = [], {}
    for r in rows:
        if r["suspicious"] or per.get(r["make"], 0) >= PER_BRAND:
            continue
        per[r["make"]] = per.get(r["make"], 0) + 1
        out.append(r)
        if len(out) == TOP:
            break
    ids = {id(r) for r in out}
    return out, [r for r in rows if id(r) not in ids][:30]


mine, mine_more = top([r for r in rows if r["make"] not in score.WEAPONS])  # no weapons makers
yours, yours_more = top([r for r in rows if r["yours"]])
alg, alg_more = top(alg_rows)
for r in {id(r): r for r in mine + yours + alg}.values():  # a small photo copy for every top tile
    if r["images"] and not os.environ.get("NO_THUMBS"):
        r["thumb"] = sources.thumb(r["images"][0])
for r in rows + alg_rows:  # links for the photos that load straight from Sauto's photo server
    r["images"] = [u + sources.SMALL for u in r["images"]]

summary = {
    "updated": today.isoformat(), "max_price": MAX_PRICE, "found": len(ads), "passed": len(cands),
    "checked": len(rows), "great": sum(r["label"] in ("Great value", "Fantastic value") for r in rows), "new": sum(r["new"] for r in rows),
    "errors": errors, "sources": ["Sauto.cz"], "wishes": [w[0] for w in score.WISH],
    "alg_aids": alg_aids, "alg_rules": {"max_months": algeria.MAX_MONTHS, "max_cc": algeria.MAX_CC, "max_price": algeria.MAX_BUDGET},
    "weapons": score.WEAPONS, "borderline": score.WEAPONS_BORDERLINE,
    "limits": {"min_year": score.MIN_YEAR, "max_km": score.MAX_KM},
}
for r in rows:
    r.pop("wish_all", None)
report = {"meta": summary, "yours": {"top": yours, "more": yours_more}, "mine": {"top": mine, "more": mine_more},
          "algeria": {"top": alg, "more": alg_more}}
(out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
print(json.dumps(summary, ensure_ascii=False))
for name, lst in (("YOURS", yours), ("MINE", mine), ("ALGERIA", alg)):
    print(name)
    for r in lst:
        print(f"  {r['score']:3d} {r['label']:11s} {r['title']:32s} {r['km']:>7} km {r['price']:>9} Kč gap {r['gap']:+.2f} rel {r['reliability']} wish {len(r['wish'])} {r['url']}")
