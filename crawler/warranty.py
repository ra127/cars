"""Warranty facts for each car tile.

factory(): the brand's standard new-car warranty in Czechia and how much of it is left, counted
from first registration. Checked 1 January 2027 (brand sites; skrblik.cz 2026 comparison).
extra(): extra warranty the seller mentions in the ad text (extended, dealer or approved-used
programmes, or one you can buy), turned into a short English line.
"""
import re
from datetime import date

SKRBLIK = "https://www.skrblik.cz/auto/nakup-noveho-auta/zaruka-na-nove-auto"
# make: (years, km limit or None for unlimited, extension you can get or buy, source URL)
# Checked 1 January 2027 against each maker's Czech price lists / warranty pages where they state it,
# otherwise the skrblik.cz 2026 comparison of Czech new-car warranties.
STANDARD = {
    "Toyota": (3, 100_000, "Toyota Extracare +2 years / 160,000 km can be bought", "https://pdf.sites.toyota.cz/cenik_corolla_ts_2026.pdf"),
    "Lexus": (3, 100_000, "Lexus extended warranty can be bought", "https://www.lexus.cz/new-cars/nx/reliability-and-warranty"),
    "Mazda": (3, 100_000, "", "https://fdrive.cz/clanky/mazda-vytahla-silny-trumf-v-cele-evrope-zdvojnasobila-zaruku-9733"),  # 6 / 150,000 from Sept 2022, see below
    "Kia": (7, 150_000, "", "https://www.kia.com/cz/servis/zaruky-navody/kia-7-year-warranty/"),
    "Hyundai": (5, None, "", "https://www.hyundai.com/cz/servis-a-prislusenstvi/servis/proc-servis-hyundai/zaruka.html"),
    "Genesis": (5, None, "", ""),
    "Chery": (7, 150_000, "", "https://www.autohled.cz/magazin/chery-tiggo-8-recenze-2026-sedm-mist-za-cenu-peti-ale-s-kompromisy-v-rizeni/11190"), "MG": (7, 150_000, "", ""), "Jaecoo": (7, 150_000, "", ""), "Omoda": (7, 150_000, "", ""),
    "BYD": (6, 150_000, "", ""), "Tesla": (4, 80_000, "", ""), "BAIC": (5, 100_000, "", ""),
    "Renault": (5, 100_000, "cover can be raised to 150,000 km for a fee", "https://cdn.group.renault.com/ren/cz/pdf/pricelists/arkana-cenik.pdf.asset.pdf/40b5a74d7b.pdf"),
    "Dacia": (3, 100_000, "Dacia service contracts up to 5 years can be bought", SKRBLIK),
    "Mitsubishi": (5, 100_000, "up to 8 years / 160,000 km if serviced at Mitsubishi dealers",
                   "https://www.auto.cz/mitsubishi-v-cesku-zlevnuje-o-vice-nez-200-tisic-navic-mate-klid-az-na-8-let-161276"),
    "Nissan": (3, 100_000, "extension up to 10 years / 150,000 km can be bought", "https://www.autobond.cz/wp-content/uploads/2020/09/NEW_X-TRAIL_CZ.pdf"), "Honda": (3, 100_000, "", SKRBLIK),
    "Suzuki": (3, 100_000, "", ""), "Subaru": (3, 100_000, "", ""),
    "Land Rover": (3, None, "extended warranty can be bought", ""), "Jaguar": (3, None, "extended warranty can be bought", ""),
    "Volvo": (2, None, "extension to 5 years / 200,000 km can be bought (new Volvos are often sold with it included)",
              "https://www.volvocars.com/cz/l/zaruka/prodlouzena-nove-vozy/"),
    "BMW": (2, None, "BMW Repair Inclusive up to 6 years / 200,000 km can be bought with a new car", "https://www.bmw.cz/content/dam/bmw/marketCZ/bmw_cz/all-models/ceniky-2023/pricelist_062023/G05_F95_0823_CZ_online.pdf"),
    "Mercedes-Benz": (2, None, "extension of 1 to 3 years can be bought", SKRBLIK),
    "Audi": (2, None, "extension up to 5 years / 150,000 km can be bought", SKRBLIK),
    "Volkswagen": (2, None, "extension up to 5 years / 150,000 km can be bought", SKRBLIK),
    "Škoda": (2, None, "extension up to 5 years / 200,000 km can be bought", SKRBLIK),
    "Seat": (2, None, "extension up to 5 years / 100,000 km can be bought", SKRBLIK),
    "Cupra": (2, None, "extension up to 5 years / 100,000 km can be bought", SKRBLIK),
    "Ford": (2, None, "Ford Protect up to 8 years can be bought", SKRBLIK),
    "Peugeot": (2, None, "extended warranty can be bought", SKRBLIK),
    "Citroën": (2, None, "extended warranty can be bought", SKRBLIK),
    "Opel": (2, None, "extension up to 5 years / 200,000 km can be bought", SKRBLIK),
    "DS": (2, None, "", ""), "Fiat": (2, None, "", SKRBLIK), "Jeep": (2, None, "", ""), "Alfa Romeo": (2, None, "", SKRBLIK),
}
# Body rust-through (perforation) cover in years, where the maker's Czech terms or skrblik.cz state it.
RUST = {"Toyota": 12, "Lexus": 12, "Hyundai": 12, "Mitsubishi": 12, "Mazda": 12, "Honda": 12, "Audi": 12, "BMW": 12,
        "Mercedes-Benz": 12, "Škoda": 12, "Volkswagen": 12, "Peugeot": 12, "Fiat": 8, "Alfa Romeo": 8}
# Hybrid / electric battery cover: (years, km, note).
BATTERY = {
    "Toyota": (5, 100_000, "up to 10 years / 1,000,000 km with a yearly check at a Toyota dealer (Battery Care)"),
    "Lexus": (5, 100_000, "hybrid parts and battery"),
    "Hyundai": (8, 160_000, ""), "Chery": (8, None, "plug-in hybrids"), "Mitsubishi": (8, 160_000, ""), "Volvo": (8, 160_000, "plug-in hybrids"),
}


def battery(make, fuel):
    """(years, km, note) of hybrid / EV battery cover, or None for petrol and diesel cars."""
    if fuel not in ("Hybrid", "Electric", "Plug-in hybrid"):
        return None
    return BATTERY.get(make, (8, 160_000, "usual for plug-in hybrids and EVs, check the papers"))


def months_between(a, b):
    return (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day)


def factory(make, registered, km, year, today=None, fuel=""):
    """registered: 'YYYY-MM-DD' or 'YYYY-MM' of first registration ('' = use Jan of the model year)."""
    today = today or date.today()
    yrs, kms, ext, src = STANDARD.get(make, (2, None, "", ""))
    try:
        start = date(int(registered[:4]), int(registered[5:7] or 1), 1) if registered else date(year, 1, 1)
    except ValueError:
        start = date(year, 1, 1)
    if make == "Mazda" and start >= date(2022, 9, 1):
        yrs, kms = 6, 150_000  # Mazda's 6 years / 150,000 km for cars sold from 1 September 2022
    used = max(0, months_between(start, today))
    left = max(0, yrs * 12 - used)
    km_left = None if kms is None else max(0, kms - (km or 0))
    if km_left == 0:
        left = 0
    end_m = start.month - 1 + yrs * 12
    until = lambda n: f"{(start.month - 1 + n * 12) % 12 + 1:02d}/{start.year + (start.month - 1 + n * 12) // 12}"
    rust = RUST.get(make)
    bat = battery(make, fuel)
    return {"years": yrs, "km": kms, "from": start.strftime("%m/%Y"), "until": f"{end_m % 12 + 1:02d}/{start.year + end_m // 12}",
            "months_left": left, "km_left": km_left, "share_left": round(left / (yrs * 12), 3), "ext": ext,
            "rust": f"{rust} years, to {until(rust)}" if rust else "", "battery": (f"{bat[0]} years" + (f" / {bat[1]:,} km" if bat[1] else "") + f", to {until(bat[0])}" + (f"; {bat[2]}" if bat[2] else "")) if bat else ""}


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


def both(make, registered, km, year, text, eq=(), today=None, fuel=""):
    """Factory box and extra box together; drops ad lines that only repeat the standard warranty."""
    w = factory(make, registered, km, year, today, fuel)
    std = re.compile(rf"^(?:Factory warranty|Warranty)(?:: {w['years']} years(?:, [\d,]+ km)?)?$")
    ex = [o for o in extra(text, eq) if not std.match(o["text"])]
    if w["months_left"] > 0:
        ex = [o for o in ex if not o["text"].startswith("Seller ticks")]
    return w, ex
