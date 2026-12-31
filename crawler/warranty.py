"""Warranty facts for each car tile.

factory(): the brand's standard new-car warranty in Czechia and how much of it is left, counted
from first registration. Checked December 2026 (brand sites; skrblik.cz 2026 comparison).
extra(): extra warranty the seller mentions in the ad text (extended, dealer or approved-used
programmes, or one you can buy), turned into a short English line.
"""
import re
from datetime import date

# make: (years, km limit or None for unlimited, extension you can get or buy)
STANDARD = {
    "Toyota": (3, 100_000, "free Toyota Relax extension up to 10 years / 200,000 km with yearly Toyota dealer service"),
    "Lexus": (3, 100_000, "free Lexus Relax extension up to 10 years / 200,000 km with yearly Lexus dealer service"),
    "Mazda": (3, 100_000, "extended warranty can be bought from Mazda dealers"),  # 6 years / 150,000 km from 2024, see below
    "Kia": (7, 150_000, ""), "Hyundai": (5, None, ""), "Genesis": (5, None, ""),
    "Chery": (7, 150_000, ""), "MG": (7, 150_000, ""), "Jaecoo": (7, 150_000, ""), "Omoda": (7, 150_000, ""),
    "BYD": (6, 150_000, ""), "Tesla": (4, 80_000, ""), "BAIC": (5, 100_000, ""),
    "Renault": (5, 100_000, ""), "Dacia": (3, 100_000, "extension to 7 years / 150,000 km with Dacia dealer service"),
    "Mitsubishi": (5, 100_000, "extension up to 8 years / 160,000 km with Mitsubishi dealer service"),
    "Nissan": (3, 100_000, "Nissan 5★ extended warranty can be bought"), "Honda": (3, 100_000, ""),
    "Suzuki": (3, 100_000, "extension up to 10 years with Suzuki dealer service"), "Subaru": (3, 100_000, ""),
    "Land Rover": (3, None, "extended warranty can be bought"), "Jaguar": (3, None, "extended warranty can be bought"),
    "Volvo": (2, None, "extended warranty can be bought from Volvo dealers"),
    "BMW": (2, None, "BMW Repair Inclusive up to 6 years can be bought"),
    "Mercedes-Benz": (2, None, "Mercedes warranty extension of 1 to 3 years can be bought"),
    "Audi": (2, None, "extension up to 5 years / 150,000 km can be bought"),
    "Volkswagen": (2, None, "extension up to 5 years / 150,000 km can be bought"),
    "Škoda": (2, None, "extension up to 5 years / 200,000 km can be bought"),
    "Seat": (2, None, "extension up to 5 years / 100,000 km can be bought"),
    "Cupra": (2, None, "extension up to 5 years / 100,000 km can be bought"),
    "Ford": (2, None, "Ford Protect up to 8 years can be bought"),
    "Peugeot": (2, None, "extension up to 8 years / 160,000 km with Peugeot dealer service"),
    "Citroën": (2, None, "extension up to 8 years / 200,000 km with Citroën dealer service"),
    "Opel": (2, None, "extension up to 5 years / 200,000 km can be bought"),
    "DS": (2, None, ""), "Fiat": (2, None, ""), "Jeep": (2, None, ""), "Alfa Romeo": (2, None, ""),
}


def months_between(a, b):
    return (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day)


def factory(make, registered, km, year, today=None):
    """registered: 'YYYY-MM-DD' or 'YYYY-MM' of first registration ('' = use Jan of the model year)."""
    today = today or date.today()
    yrs, kms, ext = STANDARD.get(make, (2, None, ""))
    if make == "Mazda" and year >= 2024:
        yrs, kms = 6, 150_000  # Mazda's 6-year warranty for cars sold from 2024
    try:
        start = date(int(registered[:4]), int(registered[5:7] or 1), 1) if registered else date(year, 1, 1)
    except ValueError:
        start = date(year, 1, 1)
    used = max(0, months_between(start, today))
    left = max(0, yrs * 12 - used)
    km_left = None if kms is None else max(0, kms - (km or 0))
    if km_left == 0:
        left = 0
    end_m = start.month - 1 + yrs * 12
    return {"years": yrs, "km": kms, "from": start.strftime("%m/%Y"), "until": f"{end_m % 12 + 1:02d}/{start.year + end_m // 12}",
            "months_left": left, "km_left": km_left, "share_left": round(left / (yrs * 12), 3), "ext": ext}


PROGRAMS = [("bmw premium selection", "BMW Premium Selection"), ("das weltauto", "Das WeltAuto"), ("škoda plus", "Škoda Plus"),
            ("volvo selekt", "Volvo Selekt"), ("toyota relax", "Toyota Relax"), ("lexus relax", "Lexus Relax"),
            ("mercedes-benz certified", "Mercedes-Benz Certified"), ("junge sterne", "Mercedes Junge Sterne"),
            ("audi approved", "Audi Approved"), ("hyundai promise", "Hyundai Promise"), ("spoticar", "Spoticar"),
            ("renew", "Renault Renew"), ("cargarantie", "CarGarantie"), ("colonnade", "Colonnade")]
SENT = re.compile(r"[!?\n]|\.\s+[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]")
NOT_WARRANTY = re.compile(r"původ|najet|km\s+vozu|stáří|garance\s+ceny|vrácení", re.I)


def _num(s):
    return int(re.sub(r"\D", "", s))


def extra(text, eq=()):
    """Extra warranty offers in the ad: [{'text': ..., 'included': bool}], at most two."""
    t = (text or "").replace("\xa0", " ")
    offers = []
    for m in re.finditer(r"(?i)(záruk|garanc|warrant)", t):
        before, after = t[max(0, m.start() - 70): m.start()], t[m.start(): m.end() + 110]
        cut = SENT.search(after, m.end() - m.start())
        after = after[:cut.start() + 1] if cut else after
        cuts = list(SENT.finditer(before))
        before = before[cuts[-1].end() - 1:] if cuts else before
        s = before + after
        if NOT_WARRANTY.search(t[max(0, m.start() - 25): m.end() + 30]):
            continue  # "guarantee of origin / mileage" is not a warranty
        low = s.lower()
        if "bateri" in low and "vůz" not in low:
            kind = "Battery warranty"
        elif "prodlouž" in low:
            kind = "Extended warranty"
        elif "tovární" in low or "výrobce" in low or re.search(r"záruka\s+(?:škoda|volvo|bmw|toyota|kia|hyundai|mazda|lexus|vw|volkswagen|audi|mercedes|peugeot|renault|dacia|ford|seat|cupra)\b", low):
            kind = "Factory warranty"
        elif "minimální hodnotě" in low or "od nás" in low or "od prodejce" in low:
            kind = "Dealer warranty"
        else:
            kind = "Warranty"
        prog = next((name for k, name in PROGRAMS if k in low), "")
        terms = []
        y = re.search(r"(\d{1,2})\s*(?:let|roky|rok|years?)\b", low)
        mo = re.search(r"(\d{1,2})\s*(?:měs|mes)", low)
        km = re.search(r"(\d{2,3})\s?[ .]?\s?000\s*km", low)
        until = re.search(r"\bdo\s*(\d{1,2})\s*/\s*(\d{2,4})", low)
        worth = re.search(r"hodnot[ěy]\s*(\d{1,3}[ .]?\d{3})", low)
        if y:
            terms.append(f"{y.group(1)} years")
        elif mo:
            terms.append(f"{mo.group(1)} months")
        if km:
            terms.append(f"{_num(km.group(1))},000 km")
        if until:
            yy = until.group(2)
            terms.append(f"until {int(until.group(1)):02d}/{'20' + yy if len(yy) == 2 else yy}")
        if worth:
            terms.append(f"worth at least {_num(worth.group(1)):,} Kč")
        buy = kind != "Battery warranty" and bool(re.search(
            r"dokoup|lze\s+(?:zakoupit|prodloužit|sjednat)|možnost\w*\s+(?:sjedn|dokoup|zakoup|prodlouž)|možnost\w*(?:\s+\S+){0,4}\s+prodlouž", low))
        if not terms and not prog and not buy and kind != "Factory warranty":
            continue
        txt = kind + (f" ({prog})" if prog else "") + (": " + ", ".join(terms) if terms else "")
        if buy:
            txt += (", can be bought" if terms else " can be bought") if terms or prog or kind != "Warranty" else ""
            txt = txt if txt.strip() else "Extended warranty can be bought"
        off = {"text": txt.replace("Warranty can be bought", "Extended warranty can be bought"), "included": not buy}
        if off["text"] not in [o["text"] for o in offers]:
            offers.append(off)
        if len(offers) == 2:
            break
    if not offers and "Záruka" in eq:
        offers.append({"text": "Seller ticks \"under warranty\" (no details in the ad)", "included": True})
    return offers


def both(make, registered, km, year, text, eq=(), today=None):
    """Factory box and extra box together; drops ad lines that only repeat the standard warranty."""
    w = factory(make, registered, km, year, today)
    std = re.compile(rf"^(?:Factory warranty|Warranty)(?:: {w['years']} years(?:, [\d,]+ km)?)?$")
    ex = [o for o in extra(text, eq) if not std.match(o["text"])]
    if w["months_left"] > 0:
        ex = [o for o in ex if not o["text"].startswith("Seller ticks")]
    return w, ex
