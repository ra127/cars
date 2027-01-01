# Cars

A weekly list of the best-value **7-seat SUVs under 1.5 million Kč** for sale in Czechia, new or used.

The page has five lists, each a top 10 with at most 2 cars per brand:

- **Rabah top 10**: only Volvo, Mazda, Toyota, Chery, Lexus and BMW (dream models: Volvo XC90, Mazda CX-80, Toyota Highlander, Chery Tiggo 8).
- **Claude top 10**: the best value of any brand, Rabah's brands included, leaving out brands whose carmaker or parent group makes weapons (list and close calls in `crawler/score.py`, WEAPONS).
- **Rabah top 10 · mobile.de** and **Claude top 10 · mobile.de**: the same two lists for cars in Germany, built only from Rabah's own mobile.de search-alert emails (mobile.de's terms forbid robots on its site). Prices in euros with crowns next to them.
- **Algeria top 10**: a compact petrol automatic SUV under 700,000 Kč (no hybrids, Rabah's choice) with a camera for Rabah's dad, filtered by Algeria's private import rules (under 3 years, no diesel, max 1,600 cc). Rules and its own score are in `crawler/algeria.py`.

Each tile has a photo, two warranty boxes (factory warranty left, extra warranty in the ad), a ↗ link to the ad, the price and mileage, a **value score from 0 to 100** on a colour scale (Fantastic / Great / Good / Fair / Poor value), how many of your wishes the car ticks, the brand's reliability out of 10, a **New** label and how long ago it was listed, and one or two lines on why.

Site: https://ra127.github.io/cars/ (locked with the same passphrase as the [2027 investments dashboard](https://github.com/ra127/2027)).

Information only, not financial advice.

## How it runs

```
 Monday 06:00 UTC (GitHub Actions, free)          .github/workflows/weekly.yml
        │
        ▼
 crawler/crawl.py ──reads──► Sauto.cz public ad search (7+ seats, SUV, under the price cap)
        │         ──reads──► Sauto.cz ad details (equipment, 4x4, real seat count) for the best ~430
        │         ──reads──► Sauto.cz compact automatic petrol SUVs for the Algeria list (crawler/algeria.py)
        │         ──saves──► a small copy of the first photo of each top car
        │
        │  crawler/sources.py   talks to Sauto
        │  crawler/score.py     market price model, wish list, reliability scale → value score
        ▼
 out/report.json  (plain, never committed)
        │
        ▼
 tools/build.py ── encrypts with docs/keys.json (public key) ──► docs/data.enc.json
        │
        ▼
 bot commits docs/data.enc.json + state/seen.json to main
        │
        ▼
 GitHub Pages serves docs/ ──► docs/index.html asks for the passphrase,
                               unlocks the private key in keys.json, decrypts in the browser

 Monday 08:40 Prague (Claude scheduled task "Cars mobile.de weekly", Outlook connector)
        │
        ▼
 Claude reads the last 4 weeks of mobile.de alert emails in Rabah's Outlook
        │  writes the cars (title, €, km, PS, fuel, first registration, link) to a plain file outside the repo
        ▼
 crawler/mobilede.py ── same scoring as score.py, € → Kč at the ECB rate ──► mobilede.json (never committed)
        │
        ▼
 tools/build.py ... mobilede.json mobilede.enc.json ──► PR, merged straight away ──► docs/mobilede.enc.json
```

| Part | Where | What it does |
|---|---|---|
| Schedule | `.github/workflows/weekly.yml` | Runs every Monday at 06:00 UTC (07:00 Prague in winter), or on demand from the Actions tab ("Run workflow"). The price cap is the last number on the crawl line. |
| Fetcher | `crawler/sources.py` | Sauto's public JSON search (the same one its website uses), one request at a time with a pause. Sauto carries most dealers' stock, AAA Auto included. Photo copies are small (640 px) and live only inside the encrypted report. |
| Scoring | `crawler/score.py` | Value score = price vs market (40) + wish list (30) + brand reliability (20) + age and km (10). The market model learns each model's usual price for its age and mileage from all ads that week. Your brands, wish list, measured cabin noise in dB at 130 km/h (auto motor und sport) shown as a bar on each tile, reliability scale and limits (2016 or newer, under 120,000 km) are at the top of the file. |
| Algeria list | `crawler/algeria.py` | Compact automatic petrol SUVs (no hybrids) under 60,000 km, registered in the last 30 months, 1,600 cc or less, with a camera. Score = price (35) + reliability (25) + ease of service in Algeria (15) + driver aids (15) + age and km (10). |
| mobile.de lists | `crawler/mobilede.py` | Reads the cars Claude copied from the alert emails. The emails carry no photos, equipment or seat count, so the wish-list part is an average, the page shows a photo of the same model from the Sauto lists marked "Similar car", and price vs market compares with the other alert cars. The page converts € to Kč with the live ECB rate (Frankfurter API), falling back to the weekly rate. |
| Warranty | `crawler/warranty.py` | Two boxes on every tile: the brand's standard Czech new-car warranty (years / km, checked 1 January 2027 against each maker's Czech price list or warranty page, else the skrblik.cz 2026 comparison; the source is linked under the boxes) with the time and km left from first registration, the hybrid battery and body rust-through cover where the maker states them, and any extra warranty the seller mentions in the ad text (dealer cover, extended or approved-used programmes, cover you can buy), turned into a short English line. |
| Memory | `state/seen.json` | Hashed ad ids with the date each was first seen, so "New" works week to week. No prices or details. |
| Lock | `tools/build.py`, `docs/crypto.js`, `docs/keys.json` | Same scheme as the 2027 dashboard: each week a fresh AES key encrypts the report and is wrapped with an RSA public key. Only the passphrase unlocks the private key, so the weekly run needs no secret. |
| Site | `docs/` | Plain HTML and JS on GitHub Pages (Settings → Pages → branch `main`, folder `/docs`). |

**What Claude does:** Claude wrote and maintains the crawler, the scoring rules and the site, and researched the reliability scale (Consumer Reports 2026 brand ranking, TÜV Report 2026). The Sauto run is plain GitHub Actions with no AI step; only the mobile.de lists use a weekly Claude task, because the source is Rabah's mailbox; the judgments come from the rules in `crawler/score.py`. To change what counts as a good car, edit that file or ask Claude.

## Run it by hand

```
pip install cryptography numpy
python3 crawler/crawl.py out state/seen.json 1500000   # prints both top 10s
python3 tools/build.py out docs                        # writes docs/data.enc.json
python3 crawler/mobilede.py listings.json out 24.3     # mobile.de lists from alert cars (€→Kč rate)
python3 tools/build.py out docs mobilede.json mobilede.enc.json
```
