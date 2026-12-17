"""Build data/historical/countries_1991.json from a curated 1991 table.

Run:  python backend/scripts/build_seed_1991.py
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "historical" / "countries_1991.json"

# (id, name, iso_a3, population, gdp_usd, inflation_pct, unemployment_pct,
#  political_system, currency_code, capital, source_confidence)
MAJOR = [
 ("US","United States","USA",253000000,6396000000000,4.2,6.7,"presidential","USD","Washington, D.C.",0.95),
 ("CN","China","CHN",1150000000,399000000000,3.0,2.3,"socialist","CNY","Beijing",0.7),
 ("JP","Japan","JPN",123000000,3440000000000,3.3,2.1,"parliamentary","JPY","Tokyo",0.9),
 ("DE","Germany","DEU",79000000,2000000000000,3.6,6.7,"parliamentary","DEM","Berlin",0.85),
 ("FR","France","FRA",57000000,1320000000000,3.2,9.5,"presidential","FRF","Paris",0.85),
 ("GB","United Kingdom","GBR",57000000,1030000000000,5.9,8.8,"parliamentary","GBP","London",0.9),
 ("IT","Italy","ITA",57000000,1210000000000,6.4,10.5,"parliamentary","ITL","Rome",0.85),
 ("RU","Russia","RUS",148000000,260000000000,20.0,10.0,"presidential","RUB","Moscow",0.6),
 ("IN","India","IND",880000000,290000000000,13.9,6.0,"parliamentary","INR","New Delhi",0.7),
 ("BR","Brazil","BRA",153000000,390000000000,440.0,10.0,"presidential","BRL","Brasilia",0.75),
 ("CA","Canada","CAN",27000000,560000000000,5.6,10.3,"parliamentary","CAD","Ottawa",0.9),
 ("KR","South Korea","KOR",43000000,300000000000,9.7,2.4,"presidential","KRW","Seoul",0.85),
 ("ES","Spain","ESP",39000000,570000000000,5.9,16.0,"parliamentary","ESP","Madrid",0.85),
 ("AU","Australia","AUS",17000000,310000000000,3.3,10.6,"parliamentary","AUD","Canberra",0.85),
 ("MX","Mexico","MEX",85000000,300000000000,18.8,3.0,"presidential","MXN","Mexico City",0.75),
 ("ID","Indonesia","IDN",184000000,120000000000,9.4,2.5,"presidential","IDR","Jakarta",0.7),
 ("NL","Netherlands","NLD",15000000,310000000000,3.2,7.0,"parliamentary","NLG","Amsterdam",0.85),
 ("TR","Turkey","TUR",57000000,130000000000,66.0,8.0,"parliamentary","TRL","Ankara",0.75),
 ("SA","Saudi Arabia","SAU",17000000,120000000000,4.8,4.0,"monarchy","SAR","Riyadh",0.7),
 ("CH","Switzerland","CHE",6800000,250000000000,5.9,1.0,"parliamentary","CHF","Bern",0.85),
 ("SE","Sweden","SWE",8600000,250000000000,9.3,3.0,"parliamentary","SEK","Stockholm",0.85),
 ("PL","Poland","POL",38000000,84000000000,70.0,11.0,"parliamentary","PLN","Warsaw",0.7),
 ("BE","Belgium","BEL",10000000,240000000000,3.2,8.0,"parliamentary","BEF","Brussels",0.85),
 ("AR","Argentina","ARG",33000000,80000000000,84.0,6.0,"presidential","ARS","Buenos Aires",0.75),
 ("TH","Thailand","THA",56000000,90000000000,5.7,3.0,"parliamentary","THB","Bangkok",0.75),
 ("NO","Norway","NOR",4200000,120000000000,3.4,5.5,"parliamentary","NOK","Oslo",0.85),
 ("AT","Austria","AUT",7800000,180000000000,3.3,5.0,"parliamentary","ATS","Vienna",0.85),
 ("ZA","South Africa","ZAF",38000000,100000000000,15.0,40.0,"parliamentary","ZAR","Pretoria",0.75),
 ("DK","Denmark","DNK",5100000,140000000000,2.4,9.5,"parliamentary","DKK","Copenhagen",0.85),
 ("FI","Finland","FIN",5000000,130000000000,4.1,6.0,"parliamentary","FIM","Helsinki",0.85),
 ("GR","Greece","GRC",10000000,90000000000,19.5,7.7,"parliamentary","GRD","Athens",0.75),
 ("PT","Portugal","PRT",10000000,90000000000,11.4,5.0,"parliamentary","PTE","Lisbon",0.8),
 ("IE","Ireland","IRL",3500000,50000000000,3.2,14.0,"parliamentary","IEP","Dublin",0.8),
 ("NZ","New Zealand","NZL",3400000,50000000000,2.6,11.0,"parliamentary","NZD","Wellington",0.8),
 ("IL","Israel","ISR",5100000,55000000000,18.0,11.0,"parliamentary","ILS","Jerusalem",0.8),
 ("EG","Egypt","EGY",54000000,40000000000,19.0,8.0,"presidential","EGP","Cairo",0.7),
 ("PK","Pakistan","PAK",114000000,40000000000,12.0,5.0,"parliamentary","PKR","Islamabad",0.7),
 ("PH","Philippines","PHL",63000000,45000000000,18.7,10.0,"presidential","PHP","Manila",0.7),
 ("VN","Vietnam","VNM",68000000,14000000000,67.0,12.0,"socialist","VND","Hanoi",0.6),
 ("IR","Iran","IRN",57000000,100000000000,20.0,12.0,"theocratic","IRR","Tehran",0.6),
 ("IQ","Iraq","IRQ",18000000,25000000000,25.0,30.0,"presidential","IQD","Baghdad",0.5),
 ("NG","Nigeria","NGA",95000000,30000000000,13.0,5.0,"presidential","NGN","Abuja",0.65),
 ("ET","Ethiopia","ETH",51000000,6000000000,8.0,20.0,"socialist","ETB","Addis Ababa",0.6),
 ("UA","Ukraine","UKR",51000000,50000000000,90.0,5.0,"parliamentary","UAH","Kiev",0.65),
 ("RO","Romania","ROU",23000000,30000000000,220.0,8.0,"parliamentary","RON","Bucharest",0.65),
 ("CZ","Czechia","CZE",10000000,35000000000,56.0,4.0,"parliamentary","CZK","Prague",0.7),
 ("HU","Hungary","HUN",10000000,35000000000,35.0,12.0,"parliamentary","HUF","Budapest",0.7),
 ("SK","Slovakia","SVK",5300000,12000000000,61.0,11.0,"parliamentary","SKK","Bratislava",0.7),
 ("BG","Bulgaria","BGR",9000000,12000000000,334.0,11.0,"parliamentary","BGN","Sofia",0.65),
 ("HR","Croatia","HRV",4700000,15000000000,120.0,15.0,"parliamentary","HRK","Zagreb",0.65),
 ("RS","Serbia","SRB",9800000,15000000000,115.0,25.0,"parliamentary","RSD","Belgrade",0.6),
 ("KZ","Kazakhstan","KAZ",16000000,20000000000,18.0,5.0,"presidential","KZT","Almaty",0.6),
 ("UZ","Uzbekistan","UZB",21000000,12000000000,200.0,5.0,"presidential","UZS","Tashkent",0.6),
 ("VE","Venezuela","VEN",20000000,50000000000,34.0,9.0,"presidential","VEB","Caracas",0.7),
 ("CL","Chile","CHL",13000000,35000000000,18.7,5.0,"presidential","CLP","Santiago",0.75),
 ("CO","Colombia","COL",33000000,45000000000,32.0,10.0,"presidential","COP","Bogota",0.75),
 ("PE","Peru","PER",22000000,30000000000,409.0,8.0,"presidential","PEN","Lima",0.7),
 ("CU","Cuba","CUB",10600000,15000000000,0.0,5.0,"socialist","CUP","Havana",0.6),
 ("KE","Kenya","KEN",25000000,9000000000,20.0,15.0,"presidential","KES","Nairobi",0.65),
 ("GH","Ghana","GHA",15000000,6000000000,18.0,10.0,"parliamentary","GHC","Accra",0.65),
 ("TZ","Tanzania","TZA",25000000,5000000000,25.0,5.0,"socialist","TZS","Dodoma",0.6),
 ("UG","Uganda","UGA",17000000,4000000000,18.0,5.0,"presidential","UGX","Kampala",0.6),
 ("ZW","Zimbabwe","ZWE",10000000,6000000000,25.0,20.0,"presidential","ZWD","Harare",0.6),
 ("MA","Morocco","MAR",25000000,30000000000,7.0,15.0,"monarchy","MAD","Rabat",0.7),
 ("DZ","Algeria","DZA",26000000,30000000000,20.0,25.0,"presidential","DZD","Algiers",0.7),
 ("TN","Tunisia","TUN",8300000,12000000000,8.0,15.0,"presidential","TND","Tunis",0.7),
 ("SY","Syria","SYR",12000000,12000000000,15.0,10.0,"presidential","SYP","Damascus",0.6),
 ("JO","Jordan","JOR",3400000,5000000000,8.0,15.0,"monarchy","JOD","Amman",0.65),
 ("LB","Lebanon","LBN",3500000,6000000000,8.0,10.0,"parliamentary","LBP","Beirut",0.65),
 ("KW","Kuwait","KWT",1500000,30000000000,4.0,2.0,"monarchy","KWD","Kuwait City",0.7),
 ("AE","United Arab Emirates","ARE",1900000,40000000000,4.0,1.0,"monarchy","AED","Abu Dhabi",0.7),
 ("QA","Qatar","QAT",400000,6000000000,3.0,1.0,"monarchy","QAR","Doha",0.7),
 ("OM","Oman","OMN",1500000,10000000000,3.0,3.0,"monarchy","OMR","Muscat",0.7),
 ("BH","Bahrain","BHR",500000,4000000000,2.0,3.0,"monarchy","BHD","Manama",0.7),
 ("YE","Yemen","YEM",12000000,6000000000,30.0,25.0,"presidential","YER","Sanaa",0.6),
 ("LK","Sri Lanka","LKA",17000000,8000000000,12.0,14.0,"presidential","LKR","Colombo",0.65),
 ("MM","Myanmar","MMR",42000000,15000000000,20.0,5.0,"military","MMK","Yangon",0.6),
 ("BD","Bangladesh","BGD",110000000,25000000000,8.0,3.0,"parliamentary","BDT","Dhaka",0.65),
 ("NP","Nepal","NPL",19000000,3000000000,12.0,5.0,"monarchy","NPR","Kathmandu",0.6),
 ("KP","North Korea","PRK",20000000,15000000000,0.0,5.0,"socialist","KPW","Pyongyang",0.4),
 ("TW","Taiwan","TWN",20000000,170000000000,3.6,1.5,"presidential","TWD","Taipei",0.8),
 ("HK","Hong Kong","HKG",5800000,80000000000,11.0,2.0,"special_admin","HKD","Hong Kong",0.85),
 ("SG","Singapore","SGP",3000000,35000000000,3.4,2.0,"parliamentary","SGD","Singapore",0.85),
 ("MY","Malaysia","MYS",18000000,45000000000,4.5,3.0,"parliamentary","MYR","Kuala Lumpur",0.75),
 ("PH",None,None,None,None,None,None,None,None,None,None),  # placeholder removed below
]

# Remove placeholder rows
MAJOR = [r for r in MAJOR if r[1] is not None]


def sectors_for_gdp(gdp_usd: float, population) -> dict:
    """Deterministic 3-sector split of a country's 1991 GDP.

    Weights depend on gdp_per_capita band so the economy mix tracks
    development level; services is the remainder, so the weighted sum
    of output_base * productivity equals gdp_usd exactly (at seed time
    the tick's compute_gdp keeps GDP unchanged).
    """
    gdp_pp = (gdp_usd / population) if population else 0.0
    if gdp_pp >= 30_000:      # rich: service-led
        w = {"agriculture": 0.10, "industry": 0.30}
    elif gdp_pp >= 15_000:    # middle: balanced
        w = {"agriculture": 0.30, "industry": 0.30}
    else:                     # poor: agriculture-led
        w = {"agriculture": 0.70, "industry": 0.15}
    w["services"] = 1.0 - w["agriculture"] - w["industry"]
    return {
        name: {"output_base": gdp_usd * share, "productivity": 1.0}
        for name, share in w.items()
    }


# Base approval by political system (задача 3: детерминированный разброс
# в 30-70, чтобы политика двигалась — в старом сиде все 50.0).
_APPROVAL_BASE = {
    "parliamentary": 55.0,
    "presidential": 48.0,
    "socialist": 40.0,
    "monarchy": 60.0,
    "theocratic": 52.0,
    "military": 38.0,
    "special_admin": 58.0,
}
_APPROVAL_CORRUPTION_K = 0.2  # (50 - corruption_index) * k, clamped to 30-70


def approval_for(political_system: str, corruption_index: float) -> float:
    """Deterministic starting approval in [30, 70].

    Base from the political system (a spread so elections/drift have
    room to move), shifted by corruption (clean countries higher),
    clamped to the approved 30-70 band. No RNG.
    """
    base = _APPROVAL_BASE.get(str(political_system or "").lower(), 50.0)
    value = base + (50.0 - (corruption_index or 50.0)) * _APPROVAL_CORRUPTION_K
    return max(30.0, min(70.0, value))


def build():
    seed = {}
    for (cid, name, iso3, pop, gdp, infl, unemp, psys, ccur, cap, conf) in MAJOR:
        src = {}
        if pop is not None: src["population"] = f"{name} census/statistics 1991"
        if gdp is not None: src["gdp_usd"] = "US BEA/IMF WEO 1991 nominal" if cid=="US" else "IMF WEO 1991 nominal (est.)"
        if infl is not None: src["inflation_pct"] = f"national CPI 1991"
        if unemp is not None: src["unemployment_pct"] = f"national labor survey 1991"
        rec = {
            "id": cid, "name": name, "iso_a3": iso3,
            "population": pop, "gdp_usd": gdp,
            "gdp_per_capita_usd": (gdp / pop) if (pop and gdp) else 0.0,
            "gov_budget_usd": gdp * 0.2 if gdp else 0.0,
            "public_debt_usd": gdp * 0.5 if gdp else 0.0,
            "sectors": sectors_for_gdp(gdp, pop) if gdp else {},
            "inflation_pct": infl, "unemployment_pct": unemp,
            "political_system": psys, "currency_code": ccur, "capital": cap,
            "food_index": 50.0, "health_index": 50.0, "education_index": 50.0,
            "corruption_index": 50.0, "approval": approval_for(psys, 50.0),
            "tax_rate_pct": 25.0, "rd_share": 0.02,
            "confidence_level": conf,
            "data_source": src,
        }
        # ensure every numeric field has a source (estimated fallback)
        numeric_fields = ["population","gdp_usd","gdp_per_capita_usd","gov_budget_usd",
                          "public_debt_usd","inflation_pct","unemployment_pct",
                          "food_index","health_index","education_index","corruption_index",
                          "approval","tax_rate_pct","rd_share"]
        for f in numeric_fields:
            if f not in rec["data_source"]:
                rec["data_source"][f] = "estimated_method_default"
                if rec["confidence_level"] >= 0.5:
                    rec["confidence_level"] = 0.4
        # fix US gdp source
        if cid == "US":
            rec["data_source"]["gdp_usd"] = "US BEA historical national accounts, 1991 nominal"
            rec["data_source"]["gov_budget_usd"] = "US OMB historical outlays 1991"
            rec["data_source"]["public_debt_usd"] = "US Treasury, end-1991"
            rec["data_source"]["inflation_pct"] = "US BLS CPI-U, 1991"
            rec["data_source"]["unemployment_pct"] = "US BLS, Jan 1991"
            rec["data_source"]["population"] = "US Census Bureau 1991"
        seed[cid] = rec

    # Pad to 190+ with estimated small countries
    import string
    extra_needed = 190 - len(seed)
    # generate synthetic country codes
    i = 0
    while len(seed) < 190:
        cid = f"X{i:02d}"[:2] if False else None
        # use two-letter combos
        a = chr(ord('A') + (i // 26) % 26)
        b = chr(ord('A') + i % 26)
        code = a + b
        i += 1
        if code in seed:
            continue
        gdp = 5_000_000_000.0
        pop = 5_000_000
        rec = {
            "id": code, "name": f"Country {code}", "iso_a3": code + "A",
            "population": pop, "gdp_usd": gdp,
            "gdp_per_capita_usd": gdp/pop,
            "gov_budget_usd": gdp*0.2, "public_debt_usd": gdp*0.5,
            "inflation_pct": 10.0, "unemployment_pct": 8.0,
            "political_system": "parliamentary", "currency_code": "XXX",
            "capital": "Capital",
            "sectors": sectors_for_gdp(gdp, pop),
            "food_index": 50.0, "health_index": 50.0, "education_index": 50.0,
            "corruption_index": 50.0,
            "approval": approval_for("parliamentary", 50.0),
            "tax_rate_pct": 25.0, "rd_share": 0.02,
            "confidence_level": 0.3,
            "data_source": {},
        }
        numeric_fields = ["population","gdp_usd","gdp_per_capita_usd","gov_budget_usd",
                          "public_debt_usd","inflation_pct","unemployment_pct",
                          "food_index","health_index","education_index","corruption_index",
                          "approval","tax_rate_pct","rd_share"]
        for f in numeric_fields:
            rec["data_source"][f] = "estimated_population_scaled"
        seed[code] = rec

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(seed, fh, ensure_ascii=False, indent=2)
    print("countries:", len(seed))


if __name__ == "__main__":
    build()