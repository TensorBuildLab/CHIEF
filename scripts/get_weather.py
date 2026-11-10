"""Download TMYx 2011-2025 weather (EPW+DDY) from climate.onebuilding.org into data/weather/<site>/.

Selection: every Arizona station (hot-arid focus), international airports in other US states and
nearby hot-arid states, and major data-center markets worldwide (keyword match on station name).
"""
import io, os, re, sys, urllib.request, zipfile, json
from concurrent.futures import ThreadPoolExecutor

R = "https://climate.onebuilding.org"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "weather")
UA = {"User-Agent": "Mozilla/5.0 (research weather download)"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()

def listing(url):
    t = get(url).decode("latin-1")
    return re.findall(r'href="([^"]+)"', t)

GLOBAL = {  # country folder prefix -> station keywords
    "WMO_Region_2_Asia": {"IND": ["Mumbai", "Chennai", "Hyderabad", "Delhi", "Bengaluru", "Pune"], "ARE": ["Dubai", "Abu.Dhabi"],
                          "SAU": ["Riyadh", "Jeddah", "Dammam"], "QAT": ["Doha"], "JPN": ["Tokyo", "Osaka"], "KOR": ["Seoul", "Incheon"],
                          "CHN": ["Beijing", "Shanghai", "Guangzhou", "Urumqi", "Guiyang"], "HKG": [""], "TWN": ["Taipei"],
                          "MYS": ["Kuala.Lumpur", "Johor", "Senai"], "IDN": ["Jakarta", "Soekarno"], "THA": ["Bangkok", "Suvarnabhumi"],
                          "KWT": ["Kuwait"], "OMN": ["Muscat"], "BHR": ["Bahrain"], "IRN": ["Tehran"], "PAK": ["Karachi", "Lahore"],
                          "VNM": ["Ho.Chi.Minh", "Hanoi"], "PHL": ["Manila"], "KAZ": ["Almaty"]},
    "WMO_Region_6_Europe": {"NLD": ["Schiphol"], "GBR": ["Heathrow", "Manchester"], "FRA": ["Paris-Charles", "Marseille"],
                            "NOR": ["Oslo"], "FIN": ["Helsinki"], "DNK": ["Copenhagen", "Kastrup"], "ITA": ["Milano", "Roma"],
                            "POL": ["Warszawa", "Warsaw"], "TUR": ["Istanbul", "Ankara"], "PRT": ["Lisboa"], "GRC": ["Athens", "Athinai"],
                            "ISR": ["Ben.Gurion", "Tel.Aviv"], "CHE": ["Zurich"], "AUT": ["Wien", "Schwechat"], "BEL": ["Brussels", "Zaventem"],
                            "ISL": ["Keflavik"], "CYP": ["Larnaca"]},
    "WMO_Region_1_Africa": {"EGY": ["Cairo"], "ZAF": ["Johannesburg", "Cape.Town"], "MAR": ["Casablanca"], "NGA": ["Lagos"], "KEN": ["Nairobi"]},
    "WMO_Region_3_South_America": {"BRA": ["Sao.Paulo", "Guarulhos", "Fortaleza"], "CHL": ["Santiago"], "ARG": ["Buenos.Aires", "Ezeiza"],
                                   "COL": ["Bogota"], "PER": ["Lima"]},
    "WMO_Region_5_Southwest_Pacific": {"AUS": ["Sydney", "Melbourne", "Perth", "Alice.Springs", "Brisbane"], "SGP": [""], "NZL": ["Auckland"]},
    "WMO_Region_4_North_and_Central_America": {"MEX": ["Queretaro", "Monterrey", "Mexicali", "Hermosillo", "Mexico.City"],
                                               "CAN": ["Toronto", "Vancouver", "Calgary"]},
}
HOT_ARID_US = ["AZ", "NV", "NM", "UT", "TX", "CA"]

def zips_under(url, depth=0):
    out = []
    for h in listing(url):
        if h.endswith(".zip") and "TMYx.2011-2025" in h:
            out.append(url + h)
        elif depth < 1 and h.endswith("/") and not h.startswith(("/", "..", "http")) and re.match(r"^[A-Z]{2,3}_", h):
            try:
                out += zips_under(url + h, depth + 1)
            except Exception:
                pass
    return out

def pick(urls, keys, cap=None):
    sel = [u for u in urls if any(k in u.split("/")[-1] for k in keys)] if keys != [""] else urls
    return sel[:cap] if cap else sel

def main():
    want = []
    us = f"{R}/WMO_Region_4_North_and_Central_America/USA_United_States_of_America/"
    for st in [h[:-len("index.html")] for h in listing(us) if re.match(r"^[A-Z]{2}_[A-Za-z_]+/index.html$", h)]:
        z = zips_under(us + st, 1)
        if st.startswith("AZ_"):
            want += z
        elif st[:2] in HOT_ARID_US:
            want += pick(z, ["Intl.AP", "Muni.AP"], 6)
        else:
            want += pick(z, ["Intl.AP"], 2)
    for reg, cc in GLOBAL.items():
        for h in listing(f"{R}/{reg}/default.html"):
            m = re.match(r"^([A-Z]{3})_[^/]+/index.html$", h)
            if m and m.group(1) in cc:
                base = f"{R}/{reg}/{h[:-len('index.html')]}"
                try:
                    want += pick(zips_under(base), cc[m.group(1)], 4)
                except Exception as e:
                    print("skip", base, e)
    want = sorted(set(want))
    print(len(want), "stations selected", flush=True)
    os.makedirs(OUT, exist_ok=True)

    def dl(u):
        site = u.split("/")[-1][:-4]
        d = os.path.join(OUT, site)
        if os.path.exists(os.path.join(d, site + ".epw")):
            return site, "have"
        try:
            z = zipfile.ZipFile(io.BytesIO(get(u)))
            os.makedirs(d, exist_ok=True)
            for n in z.namelist():
                if n.endswith((".epw", ".ddy", ".stat")) and "/" not in n and ".." not in n:
                    open(os.path.join(d, n), "wb").write(z.read(n))
            return site, "ok"
        except Exception as e:
            return site, f"fail {e}"
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(dl, want))
    json.dump(res, open(os.path.join(OUT, "download_log.json"), "w"), indent=0)
    print(sum(r[1] in ("ok", "have") for r in res), "stations available")

if __name__ == "__main__":
    main()
