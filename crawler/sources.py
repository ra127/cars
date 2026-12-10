"""Read 7-seat SUV ads from Sauto.cz.

Sauto's own website loads its ads from a public JSON search. We use the same search, one
request at a time with a pause, like a person browsing. Sauto also carries the stock of most
big dealers (AAA Auto, Autoesa and others), so one source covers most of the market.
"""
import base64, json, time, urllib.request, urllib.error

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
PAUSE = 0.6
SEARCH = ("https://www.sauto.cz/api/v1/items/search?category_id=838&vehicle_body_seo=suv"
          "&capacity_from=7&price_to={max_price}&limit=100&offset={offset}")
DETAIL = "https://www.sauto.cz/api/v1/items/{id}"


def get(url, tries=3, raw=False):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "cs,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(PAUSE)
                body = r.read()
                return body if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            err = e
        except Exception as e:  # network hiccup: wait and retry
            err = e
        time.sleep(3 * (i + 1))
    print("  fetch failed:", url, err)
    return None


def search(max_price):
    """Every SUV ad with 7+ seats under max_price (new, demo and used)."""
    out, offset = [], 0
    while True:
        j = get(SEARCH.format(max_price=max_price, offset=offset))
        res = (j or {}).get("results") or []
        out += res
        offset += len(res)
        if not res or offset >= j["pagination"]["total"] or offset >= 5000:
            break
    print("sauto search:", len(out))
    return out


def detail(ad_id):
    j = get(DETAIL.format(id=ad_id))
    return (j or {}).get("result")


def ad_url(r):
    return f"https://www.sauto.cz/osobni/detail/{r['manufacturer_cb']['seo_name']}/{r['model_cb']['seo_name']}/{r['id']}"


# The photo server only answers for the sizes Sauto's own pages ask for, so we use those.
SMALL = "?fl=exf|res,360,270,3|jpg,80,,1"
LARGE = "?fl=exf|crr,1.33333,0|res,640,480,1|wrm,/watermark/sauto.png,10,10|jpg,80,,1"


def image_urls(r, n=3):
    """Base photo links (no size); add SMALL or LARGE before use."""
    return ["https:" + i["url"] if i["url"].startswith("//") else i["url"] for i in (r.get("images") or [])[:n]]


def thumb(url):
    """A small copy of the first photo, kept inside the encrypted report so the tile still has
    a picture if the photo site blocks outside links or the ad is taken down."""
    body = get(url + LARGE, raw=True, tries=2) or get(url + SMALL, raw=True, tries=2)
    if not body or len(body) > 250_000 or not body[:3] == b"\xff\xd8\xff":
        return None
    return "data:image/jpeg;base64," + base64.b64encode(body).decode()
