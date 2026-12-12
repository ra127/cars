"""Turn raw Sauto ads into a value score from 0 to 100.

    Value score = price vs market (40) + your wish list (30) + brand reliability (20) + age and km (10)

Price vs market: a simple model learns what each model usually sells for at a given age and
mileage, from every 7-seat SUV ad on Sauto this week. A car priced 20% under that scores full
marks; one at the usual price scores half. Far below market (over 35%) is suspicious (damage,
import, a leasing-only price), so it is capped and flagged.

All the rules, weights and the reliability scale live in this file, so they are easy to change.
"""
import math, re
from datetime import date
import numpy as np

# Rabah's shortlist (the "Your brands" tab).
YOUR_BRANDS = {"Volvo", "Mazda", "Toyota", "Chery", "Lexus", "BMW"}
DREAM_MODELS = {("Volvo", "XC90"), ("Mazda", "CX-80"), ("Toyota", "Highlander"), ("Chery", "Tiggo 8"), ("Chery", "Tiggo 8 PHEV")}

# Brand reliability, 1 (poor) to 10 (best). Blend of Consumer Reports' 2026 brand reliability
# ranking (Toyota 1st, Lexus 3rd, BMW 5th, Kia 10th, Hyundai 12th, Audi 13th, Mazda 14th,
# Volvo 15th, VW 16th, Mercedes 19th) and Europe's TÜV Report 2026 defect rates, where Mazda,
# Toyota and Lexus do better than in the US survey, and Land Rover, Jeep and Dodge do worst.
# Chinese brands (Chery, MG, BAIC, Jaecoo...) are too new in Europe for long-term data, so they
# sit in the middle with a note.
RELIABILITY = {
    "Toyota": 10, "Lexus": 10, "Honda": 9, "Mazda": 8, "Subaru": 8,
    "BMW": 7, "Kia": 7, "Hyundai": 7, "Škoda": 7, "Mitsubishi": 7,
    "Volvo": 6, "Volkswagen": 6, "Audi": 6, "Seat": 6, "Cupra": 6, "Nissan": 6,
    "Mercedes-Benz": 5, "Ford": 5, "Peugeot": 5, "Citroën": 5, "Opel": 5, "Renault": 5, "Dacia": 6,
    "Chery": 5, "MG": 5, "Jaecoo": 5, "Omoda": 5, "BYD": 5, "SsangYong": 5, "KGM": 5, "Tesla": 5,
    "Fiat": 4, "Cadillac": 4, "Lincoln": 4, "Chevrolet": 4,
    "Land Rover": 3, "Jeep": 3, "Dodge": 3, "Chrysler": 3,
}
NEW_IN_EU = {"Chery", "MG", "Jaecoo", "Omoda", "BAIC", "SWM", "Dongfeng", "JAC", "EVO", "BYD", "Leapmotor", "Xpeng"}

# "Claude top 10" leaves out brands whose carmaker or parent group makes weapons or military
# equipment (Rabah's rule, 2026-12-12). Checked December 2026; re-check now and then.
WEAPONS = {
    "Hyundai": "Hyundai Motor Group owns Hyundai Rotem (K2 tanks) and Hyundai WIA (artillery)",
    "Kia": "builds military vehicles itself and belongs to Hyundai Motor Group (Hyundai Rotem tanks)",
    "Genesis": "Hyundai Motor Group brand (Hyundai Rotem tanks)",
    "Renault": "builds Chorus attack drones for the French army and military drones with Thales",
    "Dacia": "Renault Group brand (military drones)",
    "Chevrolet": "General Motors: GM Defense military vehicles, parts for Lockheed Martin weapons",
    "Cadillac": "General Motors (GM Defense, Lockheed Martin weapons parts)",
    "GMC": "General Motors (GM Defense, Lockheed Martin weapons parts)",
    "Buick": "General Motors (GM Defense, Lockheed Martin weapons parts)",
    "Land Rover": "owned by Tata Motors; Tata Group's Tata Advanced Systems makes military vehicles and weapons",
    "Jaguar": "owned by Tata Motors; Tata Group's Tata Advanced Systems makes military vehicles and weapons",
    "Subaru": "Subaru Corporation builds military helicopters for Japan's army",
}
# Close calls kept in for now and shown on the page, so Rabah can decide.
WEAPONS_BORDERLINE = {
    "Mercedes-Benz": "builds military G-Class versions (unarmed) and is exploring an anti-drone G-Class with Tytan",
    "Volkswagen": "VW Group's MAN owns 49% of Rheinmetall MAN Military Vehicles (army trucks)",
    "Škoda": "VW Group (49% of Rheinmetall MAN army trucks)",
    "Audi": "VW Group (49% of Rheinmetall MAN army trucks)",
    "Seat": "VW Group (49% of Rheinmetall MAN army trucks)", "Cupra": "VW Group (49% of Rheinmetall MAN army trucks)",
    "Ford": "bidding to build an army squad vehicle, not producing weapons",
    "Mitsubishi": "Mitsubishi Motors is a separate company from Mitsubishi Heavy Industries, which makes weapons",
}

# Model facts the ads don't carry.
# Second row: "3" = three separate seats that slide and fold on their own; "split" = 40/20/40 bench.
SECOND_ROW = {
    ("Peugeot", "5008"): "3", ("Volvo", "XC90"): "3", ("Renault", "Espace"): "3", ("Audi", "Q7"): "3", ("Audi", "SQ7"): "3",
    ("Volkswagen", "Tayron"): "split", ("BMW", "X7"): "split", ("BMW", "X5"): "split",
    ("Land Rover", "Discovery"): "split",
}
# Cabin noise, from measured road tests: 3 Whisper quiet, 2 Quiet, 1 Average, 0 Noisy.
# auto motor und sport, dB(A) at 130 km/h: Mercedes GLE 63, BMW X5 65, Volvo XC90 (2020+) 65,
# Audi Q7 66, Škoda Kodiaq 68 to 70, Kia Sorento 69 to 70, Mazda CX-60 (CX-80's platform) 69,
# old Volvo XC90 D5 69, Peugeot 5008 70. US tests at 70 mph rank Toyota Highlander and Hyundai
# Palisade among the quietest 3-row SUVs, and Escalade, Navigator and XC90 62 to 63 dB(A).
QUIET = {
    "Mercedes-Benz GLS": 3, "Mercedes-Benz GL": 3, "Mercedes-Benz GLE": 3, "BMW X7": 3, "BMW X5": 3,
    "Audi Q7": 3, "Audi SQ7": 3, "Volkswagen Touareg": 3, "Cadillac Escalade": 3, "Lincoln Navigator": 3,
    "Land Rover Range Rover": 3, "Tesla Model X": 3, "Toyota Highlander": 3, "Hyundai Palisade": 3,
    "Volvo XC90": 2, "Mazda CX-80": 2, "Mazda CX-9": 2, "Škoda Kodiaq": 2, "Kia Sorento": 2,
    "Volkswagen Tayron": 2, "Volkswagen Tiguan Allspace": 2, "Seat Tarraco": 2, "Hyundai Santa Fe": 2,
    "Hyundai Grand Santa Fe": 2, "Land Rover Discovery": 2, "Dodge Durango": 2, "Ford Explorer": 2,
    "Nissan Pathfinder": 2, "Subaru Ascent": 2, "Kia Telluride": 2, "Toyota Land Cruiser": 2,
    "Mitsubishi Outlander": 0, "Fiat Freemont": 0, "Chevrolet Captiva": 0, "SsangYong Rexton": 0, "KGM Rexton": 0,
    "Citroën C-Crosser": 0, "Peugeot 4007": 0, "Mitsubishi Pajero": 0,
}
QUIET.update({f"Lexus {m}": 3 for m in ("RX", "RX L", "LX", "GX", "TX")})
QUIET_LABEL = {3: "Whisper quiet", 2: "Quiet cabin", 1: "", 0: "Noisy cabin"}


# Measured cabin noise in dB(A) at 130 km/h, from auto motor und sport test data pages
# (automatic versions). (dB, note): the note says when a figure is borrowed from a sister car.
NOISE_DB = {
    "Mercedes-Benz GLE": (63, ""), "BMW X5": (65, ""), "Audi Q7": (66, ""), "Audi SQ7": (66, "same body as Q7"),
    "BMW X7": (67, ""), "Mercedes-Benz GLS": (68, ""), "Škoda Kodiaq": (68, ""), "Kia Sorento": (69, ""),
    "Toyota Highlander": (69, ""), "Mazda CX-80": (69, "estimate: sister car CX-60"),
    "Peugeot 5008": (70, ""), "Volkswagen Tiguan Allspace": (70, ""),
}


def noise_db(d):
    """(dB, note) or (None, '') when no test measured this model."""
    if d["make"] == "Volvo" and d["model"] == "XC90":
        return (65, "") if d["year"] >= 2020 else (69, "")  # updated XC90 65, early D5 69
    return NOISE_DB.get(f"{d['make']} {d['model']}", (None, ""))


def quiet_level(d, eq=()):
    db, _ = noise_db(d)
    if db is not None:  # measured: 66 or less whisper quiet, 67 to 69 quiet, 70+ average
        q = 3 if db <= 66 else 2 if db <= 69 else 1
    else:
        q = QUIET.get(f"{d['make']} {d['model']}", 1)
    if "Akustická skla" in eq:  # acoustic glass fitted
        q = min(3, q + 1)
    return q


# Wish list: (label, points, test on the ad's equipment names). 30 points in total after scaling.
EQ = lambda *names: (lambda eq, d: any(n in eq for n in names))
WISH = [
    ("3 separate 2nd-row seats", 10, lambda eq, d: SECOND_ROW.get((d["make"], d["model"])) == "3"),
    ("4x4", 10, lambda eq, d: d["drive"] == "4x4"),
    ("Remote heating / start by phone", 8, EQ("Nezávislé topení", "Nezávislé topení s čas. předehřívačem", "Mobilní připojení")),
    ("Quiet cabin", 16, lambda eq, d: {3: 1, 2: 0.5}.get(quiet_level(d, eq), 0)),
    ("Head-up display", 8, EQ("Head-up display")),
    ("Massage seats", 8, EQ("Masážní sedadla")),
    ("Ventilated seats", 8, EQ("Odvětrávání sedadel", "Ventilovaná zadní sedadla")),
    ("Blind-spot warning", 8, EQ("Hlídání mrtvého úhlu")),
    ("360° camera", 8, EQ("360° monitorovací systém (AVM)")),
    ("Cool box / fridge", 6, EQ("Chladnička", "Klimatizovaná přihrádka")),
    ("Lane assist", 4, EQ("Sledování jízdního pruhu", "Lane Assist", "Asistent pro vedení vozu v jízdních pruzích", "Aktivní asistent řízení")),
    ("Waze on the car screen (CarPlay / Android Auto)", 4, EQ("Apple Car Play", "Android Auto")),
]
WISH_MAX = sum(w[1] for w in WISH)

FUEL = {"Nafta": "Diesel", "Benzín": "Petrol", "Hybridní": "Hybrid", "Elektro": "Electric", "LPG + benzín": "Petrol + LPG",
        "CNG + benzín": "Petrol + CNG", "Plug-in hybridní": "Plug-in hybrid"}
GEAR = {"Automatická": "automatic", "Manuální": "manual", "Poloautomatická": "automatic"}
CONDITION = {"Nové": "New car", "Předváděcí": "Ex-demo", "Ojeté": "Used"}

# Hard limits for a family car worth buying.
MIN_YEAR, MAX_KM, MIN_PRICE = 2016, 120_000, 150_000


def basic(r):
    """Flatten a search result into the fields we use."""
    year = int((r.get("manufacturing_date") or r.get("in_operation_date") or "1900")[:4])
    return {
        "id": r["id"], "make": r["manufacturer_cb"]["name"], "model": r["model_cb"]["name"],
        "trim": r.get("additional_model_name") or "", "price": r.get("price"), "km": r.get("tachometer") or 0,
        "year": year, "fuel": FUEL.get((r.get("fuel_cb") or {}).get("name"), (r.get("fuel_cb") or {}).get("name") or ""),
        "gearbox": GEAR.get((r.get("gearbox_cb") or {}).get("name"), ""),
        "published": (r.get("create_date") or "")[:10] or None, "dealer": (r.get("premise") or {}).get("name") or "private seller",
        "place": (r.get("locality") or {}).get("district") or "", "by_agreement": r.get("price_by_agreement"),
    }


def prefilter(d):
    return (d["price"] and not d["by_agreement"] and d["price"] >= MIN_PRICE
            and d["year"] >= MIN_YEAR and d["km"] <= MAX_KM)


class Market:
    """log(price) = model + age + mileage, fitted on all ads. Models with few ads borrow the make."""

    def __init__(self, ds, today):
        self.year = today.year
        ds = [d for d in ds if d["price"] and d["price"] > 50_000 and d["year"] >= 2005]
        cnt = {}
        for d in ds:
            cnt[(d["make"], d["model"])] = cnt.get((d["make"], d["model"]), 0) + 1
        mk = {}
        for d in ds:
            mk[d["make"]] = mk.get(d["make"], 0) + 1
        self.groups = sorted({self.group(d, cnt, mk) for d in ds})
        self.cnt, self.mk = cnt, mk
        self.ix = {g: i for i, g in enumerate(self.groups)}
        X = np.array([self.row(d) for d in ds])
        y = np.log([d["price"] for d in ds])
        self.coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ self.coef
        self.spread = float(np.std(resid))

    def group(self, d, cnt=None, mk=None):
        cnt, mk = cnt or self.cnt, mk or self.mk
        if cnt.get((d["make"], d["model"]), 0) >= 4:
            return f"{d['make']}|{d['model']}"
        if mk.get(d["make"], 0) >= 4:
            return d["make"]
        return "other"

    def row(self, d):
        v = [0.0] * len(self.groups)
        g = self.group(d)
        if g in self.ix:
            v[self.ix[g]] = 1.0
        age = max(0, self.year - d["year"])
        return v + [age, math.log1p(d["km"] / 1000)]

    def expected(self, d):
        return float(math.exp(np.array(self.row(d)) @ self.coef))


def value_label(s):
    if s >= 82:
        return "Fantastic value"
    if s >= 72:
        return "Great value"
    if s >= 62:
        return "Good value"
    if s >= 52:
        return "Fair value"
    return "Poor value"


STELLANTIS = {"Peugeot", "Citroën", "Opel", "DS", "Fiat", "Jeep"}


def reliability(d):
    """Brand score, lowered for engines with a known bad record. (score, note)"""
    rel = RELIABILITY.get(d["make"], 4)
    cc, fuel = d.get("engine_cc") or 0, d.get("fuel", "")
    if d["make"] in STELLANTIS and 1150 <= cc <= 1250 and fuel in ("Petrol", "Hybrid"):
        if d["year"] <= 2023:
            return 2, "1.2 PureTech petrol with the wet timing belt that wears early and can wreck the engine"
        if d["year"] == 2024:
            return max(3, rel - 1), "early 1.2 chain engine: camshaft gear screws fixed from February 2024, check the build date"
    return rel, ""


def judge(d, market, eq=None, drive=None):
    """Score one car. eq = equipment names from the ad's detail page (None if not read yet)."""
    exp = market.expected(d)
    gap = exp / d["price"] - 1  # +0.2 = priced 20% under the usual price
    suspicious = gap > 0.35
    p_price = max(0.0, min(40.0, 20 + gap * 100))
    if suspicious:
        p_price = min(p_price, 25.0)
    rel, rel_note = reliability(d)
    p_rel = rel * 2
    age = max(0, date.today().year - d["year"])
    p_cond = 5 * max(0.0, 1 - age / 10) + 5 * max(0.0, 1 - d["km"] / MAX_KM)
    have, p_wish = [], 15.0  # before the detail page is read, assume an average wish-list match
    if eq is not None:
        d["drive"] = drive
        got = {label: pts * float(test(eq, d)) for label, pts, test in WISH}
        have = [label for label, v in got.items() if v > 0]
        p_wish = 30 * sum(got.values()) / WISH_MAX
    score = round(p_price + p_rel + p_cond + p_wish)
    return {
        "score": score, "label": value_label(score), "expected": round(exp, -3), "gap": round(gap, 3),
        "suspicious": suspicious, "reliability": rel, "rel_note": rel_note, "wish": have,
        "quiet": QUIET_LABEL[quiet_level(d, eq or ())],
        "noise_db": noise_db(d)[0], "noise_note": noise_db(d)[1],
        "parts": {"price": round(p_price), "wish": round(p_wish), "reliability": p_rel, "condition": round(p_cond)},
    }


def title_en(d):
    """Plain English title from the facts, e.g. '2021 Volvo XC90 · 173 kW diesel, automatic'."""
    bits = [f"{d['power']} kW" if d.get("power") else "", d["fuel"].lower(), d["gearbox"]]
    return f"{d['year']} {d['make']} {d['model']}", ", ".join(b for b in bits if b)


def why(d, j):
    """One or two short sentences explaining the call."""
    s = []
    pct = round(abs(j["gap"]) * 100)
    if j["suspicious"]:
        s.append(f"Priced {pct}% under similar cars, which is unusually low: check for damage, import history or a finance-only price")
    elif j["gap"] >= 0.03:
        usual = f"{round(j['expected'], -4):,.0f}".replace(",", " ")
        s.append(f"About {pct}% under the usual price for this model, age and mileage (around {usual} Kč)")
    elif j["gap"] <= -0.03:
        s.append(f"About {pct}% over the usual price for this model, age and mileage")
    else:
        s.append("Priced about right for this model, age and mileage")
    n = len(j["wish"])
    s.append(f"ticks {n} of your {len(WISH)} wishes")
    if j.get("rel_note"):
        s.append("engine warning: " + j["rel_note"])
    elif d["make"] in NEW_IN_EU:
        s.append("brand is new in Europe, so no long-term reliability data yet")
    elif j["reliability"] >= 8:
        s.append("brand has a strong reliability record")
    elif j["reliability"] <= 3:
        s.append("brand has a weak reliability record, budget for repairs")
    txt = "; ".join(s)
    return txt[0].upper() + txt[1:] + "."
