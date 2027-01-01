#!/usr/bin/env python3
"""mobile.de lists, built from Rabah's own mobile.de search-alert emails (no crawling of mobile.de,
whose terms forbid robots). A weekly Claude task reads the alert emails in his Outlook, writes the
new cars to a plain listings file outside the repo (it keeps adding each week's alerts;
cars from alerts older than 4 weeks are dropped here), and runs this script.

Usage: python3 crawler/mobilede.py <listings.json> <out_dir> <eur_czk_rate> [rate_date]
listings.json: [{"title": "Volvo XC90 T8 AWD Ultimate Dark...", "price_eur": 56890, "km": 38500,
  "ps": 455, "fuel": "Hybrid", "ez": "09/2024", "link": "https://click.news.mobile.de/...",
  "seen": "2026-12-11", "search": "my 1st volvo"}, ...]
Writes <out_dir>/mobilede.json (plain, never committed); seal it with
python3 tools/build.py <out_dir> docs mobilede.json mobilede.enc.json
"""
import hashlib, json, re, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import score, warranty

src, out_dir, RATE = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3])
RATE_DATE = sys.argv[4] if len(sys.argv) > 4 else date.today().isoformat()
MAX_PRICE, PER_BRAND, TOP = 1_500_000, 2, 10
today = date.today()

MAKES = {"volvo": "Volvo", "mazda": "Mazda", "toyota": "Toyota", "lexus": "Lexus", "bmw": "BMW", "chery": "Chery",
         "mercedes-benz": "Mercedes-Benz", "mercedes": "Mercedes-Benz", "audi": "Audi", "skoda": "Škoda", "škoda": "Škoda",
         "vw": "Volkswagen", "volkswagen": "Volkswagen", "kia": "Kia", "hyundai": "Hyundai", "peugeot": "Peugeot",
         "citroen": "Citroën", "citroën": "Citroën", "land": "Land Rover", "ford": "Ford", "nissan": "Nissan",
         "mitsubishi": "Mitsubishi", "seat": "Seat", "cupra": "Cupra", "dacia": "Dacia", "renault": "Renault",
         "tesla": "Tesla", "jeep": "Jeep", "genesis": "Genesis", "subaru": "Subaru", "opel": "Opel", "honda": "Honda",
         "mg": "MG", "byd": "BYD", "jaecoo": "Jaecoo", "omoda": "Omoda", "dodge": "Dodge", "cadillac": "Cadillac"}
# Model names as the rest of the site spells them. Longest first, matched on letters and digits only.
MODELS = ["XC90", "CX-80", "CX-8", "CX-9", "Highlander", "Land Cruiser", "RAV4", "Tiggo 8", "Tiggo 9", "RX L", "RX", "TX", "LX", "GX",
          "X7", "X5", "GLS", "GLE", "GLB", "Q7", "SQ7", "Kodiaq", "Tiguan Allspace", "Tayron", "Touareg", "Sorento",
          "EV9", "Santa Fe", "Palisade", "5008", "Discovery Sport", "Discovery", "Defender", "Explorer", "Outlander",
          "Tarraco", "X-Trail", "Model Y", "Model X", "Ioniq 9", "Grand Cherokee"]
FUEL = {"diesel": "Diesel", "benzin": "Petrol", "hybrid": "Hybrid", "elektro": "Electric", "plug-in-hybrid": "Hybrid"}
squash = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def parse(x):
    words = x["title"].replace("...", " ").replace("…", " ").split()
    i = 0
    while i < len(words) and words[i].lower() in MAKES and (i == 0 or MAKES[words[i].lower()] == MAKES[words[0].lower()]):
        i += 1  # "Volvo Volvo XC90" and "Land Rover" both work
    make = MAKES.get(words[0].lower(), words[0]) if words else "?"
    if make == "Land Rover" and i < len(words) and words[i].lower() == "rover":
        i += 1
    rest = squash(" ".join(words[i:]))
    model = next((m for m in MODELS if rest.startswith(squash(m))), (words[i] if i < len(words) else "?"))
    if make == "Chery" and model.startswith("Tiggo 8") and "phev" in rest:
        model = "Tiggo 8 PHEV"
    m, y = (int(v) for v in x["ez"].split("/")) if x.get("ez") else (1, 1900)
    return {
        "make": make, "model": model, "trim": " ".join(words[i:]), "price_eur": x["price_eur"],
        "price": round(x["price_eur"] * RATE), "km": int(x["km"]), "year": y, "month": m,
        "fuel": FUEL.get((x.get("fuel") or "").lower(), x.get("fuel") or ""), "power": round(x["ps"] * 0.7355) if x.get("ps") else None,
        "gearbox": "", "url": x["link"], "published": x["seen"], "search": x.get("search", ""),
        "by_agreement": False, "id": "m" + hashlib.sha256(f"{x['title']}|{x['price_eur']}|{x['km']}".encode()).hexdigest()[:12],
    }


raw = [x for x in json.loads(src.read_text()) if (today - date.fromisoformat(x["seen"])).days <= 28]  # alerts older than 4 weeks are likely sold
seen, ads = set(), []
for x in sorted(raw, key=lambda x: x["seen"], reverse=True):  # newest alert wins (price drops)
    d = parse(x)
    sig = (d["make"], d["model"], d["year"], d["km"] // 500)
    if sig not in seen and d["make"] != "?":
        seen.add(sig)
        ads.append(d)
cands = [d for d in ads if score.prefilter(d) and d["price"] <= MAX_PRICE]
print(f"alert cars {len(raw)}, unique {len(ads)}, pass limits {len(cands)}")

market = score.Market(ads, today) if len(ads) >= 5 else None
rows = []
for d in cands:
    j = score.judge(d, market) if market else None
    if j is None:
        continue
    t = f"{d['year']} {d['make']} {d['model']}"
    bits = [f"{d['power']} kW" if d["power"] else "", d["fuel"].lower()]
    gap = j["gap"]
    pct = round(abs(gap) * 100)
    usual = f"{round(j['expected'] / RATE, -3):,.0f} €"
    why = ([f"About {pct}% under the usual price of the mobile.de alerts for this model, age and mileage (around {usual})"] if gap >= 0.03 else
           [f"About {pct}% over the usual price of the mobile.de alerts for this model, age and mileage"] if gap <= -0.03 else
           ["Priced about right next to the other mobile.de alerts for this model"])
    if j["suspicious"]:
        why = [f"Priced {pct}% under similar alerts, which is unusually low: check for damage or a finance-only price"]
    d["warranty"] = warranty.factory(d["make"], f"{d['year']}-{d['month']:02d}", d["km"], d["year"], today, d["fuel"])
    d["warranty_extra"] = []
    d.update(j, title=t, subtitle=", ".join(b for b in bits if b) + (" · " + d["trim"] if d["trim"] else ""),
             why="; ".join(why)[0].upper() + "; ".join(why)[1:] + ".", first_seen=d["published"],
             new=(today - date.fromisoformat(d["published"])).days <= 7, condition="Used", images=[],
             dream=(d["make"], d["model"]) in score.DREAM_MODELS, yours=d["make"] in score.YOUR_BRANDS,
             place="Germany", mobile=True, wish_unknown=True)
    for k in ("by_agreement", "trim"):
        d.pop(k, None)
    rows.append(d)
rows.sort(key=lambda r: -r["score"])


def top(rows):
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


yours, yours_more = top([r for r in rows if r["yours"]])
mine, mine_more = top([r for r in rows if r["make"] not in score.WEAPONS])
meta = {"updated": today.isoformat(), "rate": RATE, "rate_date": RATE_DATE, "max_price": MAX_PRICE,
        "max_eur": round(MAX_PRICE / RATE, -2), "alerts": len(raw), "found": len(ads), "passed": len(rows),
        "searches": sorted({x.get("search", "") for x in raw} - {""})}
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "mobilede.json").write_text(json.dumps({"meta": meta, "yours": {"top": yours, "more": yours_more},
                                                   "mine": {"top": mine, "more": mine_more}}, ensure_ascii=False, indent=1))
print(json.dumps(meta, ensure_ascii=False))
for name, lst in (("YOURS", yours), ("MINE", mine)):
    print(name)
    for r in lst:
        print(f"  {r['score']:3d} {r['title']:28s} {r['km']:>7} km {r['price_eur']:>7} € gap {r['gap']:+.2f}")
