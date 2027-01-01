"""Third list: a compact SUV Rabah can buy in Czechia and take to Algeria for his dad.

What his dad wants: reliable, compact SUV (Dacia Duster / Hyundai Tucson size, not small,
not big), automatic, petrol only (no diesel, no hybrid: Rabah's choice), with a reversing camera and driver aids.

Algeria's rules for a private import of a used car (checked December 2026; sources disagree on
details, so we take the strict side):
  - under 3 years old when it clears Algerian customs, counted from first registration;
    we keep cars first registered in the last 30 months, leaving about 6 months to buy and ship;
  - petrol, or petrol-electric hybrid, or electric; diesel is refused;
  - engine 1,600 cc or less: one source sets 1,600 cc as the limit, another uses 1,800 cc
    as the tax threshold, so 1,600 cc keeps it legal and on the lower duty;
  - one car per person every 3 years, paid from the buyer's own foreign-currency money,
    with the registration and invoice in the importer's name.

Value score, 0 to 100 = price vs market (35) + reliability (25) + easy to service in Algeria (15)
+ driver aids (15) + age and km (10).
"""
import math
from datetime import date
import numpy as np
import sources, score, warranty

SEARCH = ("https://www.sauto.cz/api/v1/items/search?category_id=838&vehicle_body_seo=suv"
          "&gearbox_seo=automaticka&engine_volume_to=1600&tachometer_to=60000&fuel_seo=benzin"
          "&price_to={max_price}&limit=100&offset={offset}")
MAX_MONTHS = 30
MAX_CC = 1600

# Compact SUVs, about 4.3 to 4.6 m long. Small (Kamiq, Yaris Cross, Captur) and big (Kodiaq,
# 5008, Santa Fe) ones are left out.
COMPACT = {
    "Dacia": {"Duster", "Bigster"}, "Hyundai": {"Tucson", "Kona"}, "Kia": {"Sportage", "Seltos", "Niro"},
    "Toyota": {"C-HR", "Corolla Cross"}, "Škoda": {"Karoq"}, "Volkswagen": {"Tiguan"},
    "Renault": {"Austral", "Arkana"}, "Peugeot": {"3008", "2008"}, "Citroën": {"C5 Aircross"},
    "Opel": {"Grandland", "Frontera"}, "Nissan": {"Qashqai"}, "Suzuki": {"S-Cross"},
    "Mitsubishi": {"ASX"}, "Honda": {"HR-V"}, "Ford": {"Kuga"}, "Seat": {"Ateca"},
    "Cupra": {"Formentor", "Terramar", "Ateca"}, "Mazda": {"CX-30"}, "Chery": {"Tiggo 7", "Tiggo 4 HEV", "Tiggo 7 PHEV"},
    "Omoda": {"5"}, "Jaecoo": {"7", "5"}, "MG": {"HS", "ZS"}, "Jeep": {"Compass"}, "Audi": {"Q3"},
    "BMW": {"X1"}, "KGM": {"Korando", "Actyon"}, "Lexus": {"UX"},
}

# How easy parts and garages are in Algeria, 0 to 3 (Claude's judgment from which brands are
# built or widely sold there: Renault/Dacia build in Oran, Fiat in Oran, Hyundai, Kia, Toyota,
# Peugeot, Suzuki and Chery have large dealer networks).
SERVICE = {
    "Dacia": 3, "Renault": 3, "Hyundai": 3, "Kia": 3, "Toyota": 3, "Peugeot": 3, "Suzuki": 3,
    "Chery": 2, "Citroën": 2, "Volkswagen": 2, "Škoda": 2, "Seat": 2, "Nissan": 2, "Fiat": 2,
    "Mitsubishi": 2, "Opel": 2, "Ford": 1, "Jaecoo": 1, "Omoda": 1, "MG": 1, "Honda": 1, "Mazda": 1,
    "Cupra": 1, "Jeep": 1, "KGM": 1, "Lexus": 1, "Audi": 0, "BMW": 0,
}

AIDS = [  # (label, points, equipment names)
    ("360° camera", 3, {"360° monitorovací systém (AVM)"}),
    ("Blind-spot warning", 3, {"Hlídání mrtvého úhlu"}),
    ("Lane assist", 2, {"Sledování jízdního pruhu", "Lane Assist", "Asistent pro vedení vozu v jízdních pruzích", "Aktivní asistent řízení"}),
    ("Adaptive cruise", 2, {"Adaptivní tempomat"}),
    ("CarPlay / Android Auto", 2, {"Apple Car Play", "Android Auto"}),
    ("Front and rear sensors", 1, {"Parkovací senzory přední"}),
    ("Keyless", 1, {"Bezklíčkové ovládání"}),
    ("Heated seats", 1, {"Vyhřívaná sedadla"}),
]
CAMERA = {"Parkovací kamera", "360° monitorovací systém (AVM)"}


def search(max_price):
    out, offset = [], 0
    while True:
        j = sources.get(SEARCH.format(max_price=max_price, offset=offset))
        res = (j or {}).get("results") or []
        out += res
        offset += len(res)
        if not res or offset >= j["pagination"]["total"] or offset >= 10000:
            break
    print("algeria search:", len(out))
    return out


def months_since(day, today):
    y, m = int(day[:4]), int(day[5:7])
    return (today.year - y) * 12 + today.month - m


MAX_BUDGET = 700_000  # Rabah's cap for Dad's car (2026-12-12); the market model still learns from all ads


def run(max_price, today, state, key, baseline, known):
    raw = search(max_price)
    by_id = {r["id"]: r for r in raw}
    ads = []
    for r in raw:
        d = score.basic(r)
        d["registered"] = (r.get("in_operation_date") or r.get("manufacturing_date") or "")[:10]
        ads.append(d)
    market = score.Market(ads, today)
    for d in ads:
        state.setdefault(key(d), today.isoformat())
    cands = [d for d in ads if d["model"] in COMPACT.get(d["make"], ()) and d["price"] and not d["by_agreement"]
             and 150_000 <= d["price"] <= MAX_BUDGET and d["registered"] and months_since(d["registered"], today) <= MAX_MONTHS]
    print("algeria candidates:", len(cands))

    def quick(d):
        gap = market.expected(d) / d["price"] - 1
        return gap * 35 + score.RELIABILITY.get(d["make"], 4) * 2.5 + SERVICE.get(d["make"], 0) * 5

    rows = []
    picks, per = [], {}
    for d in sorted(cands, key=lambda d: -quick(d)):  # best 200, at most 20 per brand so every brand gets a look
        if per.get(d["make"], 0) < 20:
            per[d["make"]] = per.get(d["make"], 0) + 1
            picks.append(d)
        if len(picks) >= 200:
            break
    for d in picks:
        det = sources.detail(d["id"])
        if not det or det.get("status") not in (None, "active"):
            continue
        cond = (det.get("condition_cb") or {}).get("name")
        fuel = (det.get("fuel_cb") or {}).get("name") or ""
        eq = {e["name"] for e in det.get("equipment_cb") or []}
        cc = det.get("engine_volume") or 0
        if cond in ("Havarované", "Nepojízdné") or fuel != "Benzín" or cc > MAX_CC or not (eq & CAMERA):
            continue
        d.update(power=det.get("engine_power"), engine_cc=cc, condition=score.CONDITION.get(cond, "Used"),
                 service_book=bool(det.get("service_book")),
                 cz_car=(det.get("country_of_origin_cb") or {}).get("name") == "Česká republika",
                 url=sources.ad_url(by_id[d["id"]]),
                 images=sources.image_urls(det) or sources.image_urls(by_id[d["id"]]))
        reg = today.isoformat()[:7] if d["condition"] == "New car" else d["registered"][:7]
        d["warranty"], d["warranty_extra"] = warranty.both(d["make"], reg, d["km"], d["year"], det.get("description"), eq, today, d.get("fuel", ""))
        exp = market.expected(d)
        gap = exp / d["price"] - 1
        suspicious = gap > 0.35
        p_price = max(0.0, min(35.0, 17.5 + gap * 87.5))
        if suspicious:
            p_price = min(p_price, 22.0)
        rel, rel_note = score.reliability(d)
        p_rel = rel * 2.5
        svc = SERVICE.get(d["make"], 0)
        have = [label for label, pts, names in AIDS if eq & names]
        p_aids = sum(pts for label, pts, names in AIDS if label in have)
        age_m = months_since(d["registered"], today)
        p_cond = 5 * max(0.0, 1 - age_m / MAX_MONTHS) + 5 * max(0.0, 1 - d["km"] / 60_000)
        s = round(p_price + p_rel + svc * 5 + p_aids + p_cond)
        first = state[key(d)]
        pub = d["published"]
        new = bool((pub and (today - date.fromisoformat(pub)).days <= 7) or (not baseline and key(d) not in known))
        left = 36 - age_m
        bits = []
        pct = round(abs(gap) * 100)
        if suspicious:
            bits.append(f"Priced {pct}% under similar cars, which is unusually low: check its history")
        elif gap >= 0.03:
            bits.append(f"About {pct}% under the usual price for this model, age and mileage")
        elif gap <= -0.03:
            bits.append(f"About {pct}% over the usual price for this model, age and mileage")
        else:
            bits.append("Priced about right for this model, age and mileage")
        bits.append(f"{cc} cc, so within Algeria's limit; first registered {d['registered'][:7]}, so about {left} months left before it turns 3")
        if rel_note:
            bits.append("engine warning: " + rel_note)
        elif svc >= 3:
            bits.append("parts and garages are easy to find in Algeria")
        elif svc == 0:
            bits.append("parts are rare and costly in Algeria")
        t, sub = score.title_en(d)
        d.update(score=s, label=score.value_label(s), expected=round(exp, -3), gap=round(gap, 3), suspicious=suspicious,
                 reliability=rel, rel_note=rel_note, service=svc, wish=have, title=t, subtitle=sub,
                 why="; ".join(bits) + ".", first_seen=first, new=new, dream=False, yours=False, alg=True,
                 months_left=left, drive="", quiet="", noise_db=None, noise_note="",
                 parts={"price": round(p_price), "reliability": round(p_rel), "service": svc * 5, "aids": p_aids, "condition": round(p_cond)})
        for k in ("by_agreement", "trim"):
            d.pop(k, None)
        rows.append(d)
    rows.sort(key=lambda r: -r["score"])
    print("algeria checked:", len(rows))
    return rows, [label for label, pts, names in AIDS], {key(d) for d in ads}
