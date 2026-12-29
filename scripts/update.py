"""Weekly data refresh for the ACCESS Energy Finance and Access Tracker.

Pulls public data and rewrites data.json. If a source fails, the previous
values for that source are kept and the failure is recorded in meta.
Sources: World Bank WDI API, World Bank Projects API, AfDB IATI data (d-portal),
Climate Watch NDC API, WHO Global Health Observatory (cooking fuels),
ESMAP Multi-Tier Framework surveys (cooking tiers), AfDB Mission 300 tracker (MapAfrica JSON) and the
World Bank Group Mission 300 Progress Portal (Power BI, read with Playwright).
"""
import json, re, sys, datetime, traceback, pathlib, io
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data.json"
TODAY = datetime.date.today().isoformat()
UA = {"User-Agent": "energy-tracker-bot/1.0"}
def sec(p, i):
    s = p.get(f"sector{i}")
    return s if isinstance(s, dict) else {}

# ISO3, ISO2, display name, World Bank projects API name
SSA = [("AGO","AO","Angola","Angola"),("BEN","BJ","Benin","Benin"),("BWA","BW","Botswana","Botswana"),("BFA","BF","Burkina Faso","Burkina Faso"),("BDI","BI","Burundi","Burundi"),("CPV","CV","Cabo Verde","Cabo Verde"),("CMR","CM","Cameroon","Cameroon"),("CAF","CF","Central African Rep.","Central African Republic"),("TCD","TD","Chad","Chad"),("COM","KM","Comoros","Comoros"),("COD","CD","DR Congo","Congo, Democratic Republic of"),("COG","CG","Rep. of Congo","Congo, Republic of"),("CIV","CI","Côte d'Ivoire","Cote d'Ivoire"),("GNQ","GQ","Equatorial Guinea","Equatorial Guinea"),("ERI","ER","Eritrea","Eritrea"),("SWZ","SZ","Eswatini","Eswatini"),("ETH","ET","Ethiopia","Ethiopia"),("GAB","GA","Gabon","Gabon"),("GMB","GM","The Gambia","Gambia, The"),("GHA","GH","Ghana","Ghana"),("GIN","GN","Guinea","Guinea"),("GNB","GW","Guinea-Bissau","Guinea-Bissau"),("KEN","KE","Kenya","Kenya"),("LSO","LS","Lesotho","Lesotho"),("LBR","LR","Liberia","Liberia"),("MDG","MG","Madagascar","Madagascar"),("MWI","MW","Malawi","Malawi"),("MLI","ML","Mali","Mali"),("MRT","MR","Mauritania","Mauritania"),("MUS","MU","Mauritius","Mauritius"),("MOZ","MZ","Mozambique","Mozambique"),("NAM","NA","Namibia","Namibia"),("NER","NE","Niger","Niger"),("NGA","NG","Nigeria","Nigeria"),("RWA","RW","Rwanda","Rwanda"),("STP","ST","São Tomé and Príncipe","Sao Tome and Principe"),("SEN","SN","Senegal","Senegal"),("SYC","SC","Seychelles","Seychelles"),("SLE","SL","Sierra Leone","Sierra Leone"),("SOM","SO","Somalia","Somalia"),("ZAF","ZA","South Africa","South Africa"),("SSD","SS","South Sudan","South Sudan"),("SDN","SD","Sudan","Sudan"),("TZA","TZ","Tanzania","Tanzania"),("TGO","TG","Togo","Togo"),("UGA","UG","Uganda","Uganda"),("ZMB","ZM","Zambia","Zambia"),("ZWE","ZW","Zimbabwe","Zimbabwe")]
NORTH = ["DZA","DJI","EGY","LBY","MAR","TUN"]
NORTH2 = ["DZ","DJ","EG","LY","MA","TN"]
AF54 = [c[0] for c in SSA] + NORTH
ALIASES = {"Democratic Republic of the Congo":"DR Congo","Democratic Republic of Congo":"DR Congo","Republic of Congo":"Rep. of Congo","Congo":"Rep. of Congo","Cote d'Ivoire":"Côte d'Ivoire","Côte d’Ivoire":"Côte d'Ivoire","Gambia":"The Gambia","Sao Tome and Principe":"São Tomé and Príncipe","Central African Republic":"Central African Rep."}
NAMES = {c[2] for c in SSA}
def norm(n):
    n = n.strip()
    return ALIASES.get(n, n)

def get(url, timeout=90, **kw):
    r = requests.get(url, headers=UA, timeout=timeout, **kw)
    r.raise_for_status()
    return r

# ---------------- World Bank WDI ----------------
def wdi():
    codes = ";".join([c[0] for c in SSA] + ["SSF"])
    out = {}
    for ind in ["EG.ELC.ACCS.ZS","EG.ELC.ACCS.RU.ZS","EG.ELC.ACCS.UR.ZS","EG.CFT.ACCS.ZS","SP.POP.TOTL"]:
        j = get(f"https://api.worldbank.org/v2/country/{codes}/indicator/{ind}?format=json&date=2015:2035&per_page=20000").json()
        d = {}
        for x in j[1] or []:
            if x["value"] is not None:
                d.setdefault(x["countryiso3code"], {})[int(x["date"])] = x["value"]
        out[ind] = d
    ssf = out["EG.ELC.ACCS.ZS"]["SSF"]
    years = sorted(y for y in ssf if y >= 2015 and all(y in out[i].get("SSF", {}) for i in out))
    S = lambda i: [round(out[i]["SSF"][y], 1) for y in years]
    pop = [out["SP.POP.TOTL"]["SSF"][y] for y in years]
    acc = dict(years=years, a=S("EG.ELC.ACCS.ZS"), r=S("EG.ELC.ACCS.RU.ZS"), u=S("EG.ELC.ACCS.UR.ZS"), c=S("EG.CFT.ACCS.ZS"))
    acc["noE"] = [round(p*(100-a)/100/1e6) for p, a in zip(pop, acc["a"])]
    acc["noC"] = [round(p*(100-c)/100/1e6) for p, c in zip(pop, acc["c"])]
    ctry = {}
    for i3, *_ in SSA:
        a = out["EG.ELC.ACCS.ZS"].get(i3, {}); c = out["EG.CFT.ACCS.ZS"].get(i3, {})
        ly = max(a) if a else None; lc = max(c) if c else None
        ru = out["EG.ELC.ACCS.RU.ZS"].get(i3, {}); ur = out["EG.ELC.ACCS.UR.ZS"].get(i3, {}); pp = out["SP.POP.TOTL"].get(i3, {})
        ctry[i3] = dict(a15=round(a.get(2015, 0), 1), aL=round(a[ly], 1) if ly else None, aY=ly,
                        c15=round(c.get(2015, 0)), cL=round(c[lc]) if lc else None,
                        rL=round(ru[max(ru)], 1) if ru else None, uL=round(ur[max(ur)], 1) if ur else None,
                        pop=pp[max(pp)] if pp else None)
    return acc, ctry

# ---------------- Verification register ----------------
import csv
REGF = ROOT / "verification" / "register.csv"
def load_register():
    reg = {}
    if REGF.exists():
        for r in csv.DictReader(REGF.open(encoding="utf-8")):
            try:
                sh = [float(r[k] or 0) for k in ("renewable_pct","fossil_pct","grid_pct","policy_pct","unclear_pct")]
                if abs(sum(sh) - 100) > 1: continue          # shares must add to 100
                reg[(r["bank"].strip(), r["id"].strip())] = dict(r, shares=sh, access=float(r["access_pct"] or 0),
                    amount=float(r["amount_usd_m"]) if r.get("amount_usd_m") else None,
                    level="confirmed" if r.get("second_check_by") else "checked")
            except Exception:
                continue
    return reg
REG = load_register()
QUEUE = []   # every project, with its verification status, written to verification/queue.csv
def apply_reg(bank, pid, es, e, acc_auto):
    """Return (split, access, status). es/e in the function's own units. acc_auto is an amount."""
    r = REG.get((bank, pid))
    if not r: return e, float(acc_auto), "unverified"
    amt = es if r["amount"] is None else r["amount"] * (1e6 if bank == "World Bank" else 1)
    return [amt*x/100 for x in r["shares"]], amt*r["access"]/100, r["level"]

# ---------------- World Bank projects ----------------
THEME_N = {"ok": 0, "fallback": 0}
def wb_access_theme(pid):
    """The World Bank's own 'Access to Energy' theme share for a project (percent), or None."""
    try:
        j = get("https://search.worldbank.org/api/v2/projects", params=dict(format="json", id=pid), timeout=60).json()
        p = next(iter((j.get("projects") or {}).values()), {})
        def walk(l):
            for t in l or []:
                if isinstance(t, dict):
                    if (t.get("name") or "").strip().lower() == "access to energy": return float(t.get("percent") or 0)
                    for k in ("theme2", "theme3", "theme_list"):
                        v = walk(t.get(k))
                        if v is not None: return v
            return None
        if not p.get("theme_list"): return None
        v = walk(p["theme_list"])
        return v if v is not None else 0.0
    except Exception:
        return None
def wb_cat(n):
    if n.startswith("Renewable"): return 0
    if re.search(r"Non-Renewable Energy Generation|Oil and Gas", n): return 1
    if "Transmission and Distribution" in n: return 2
    if "Public Administration - Energy" in n: return 3
    if re.search(r"Other Energy and Extractives|^Power$", n): return 4
    return None
ACC = re.compile(r"access|electrif|off-grid|offgrid|mini-grid|minigrid|last mile|rural|clean cooking|cookstove|solar home|lighting|peri-urban|energy inclusion|productive use|health (?:facilit|cent)|clinics?|schools?", re.I)
num = lambda s: float(str(s or "0").replace(",", "") or 0)

def wb_projects():
    fl = "id,project_name,countryshortname,boardapprovaldate,totalcommamt,ibrdcommamt,idacommamt,sector1,sector2,sector3,sector4,sector5,lendinginstr,status,regionname"
    allp, coverage = [], {}
    for reg in ["Eastern and Southern Africa", "Western and Central Africa", "Africa"]:
        os_ = 0
        while True:
            j = get("https://search.worldbank.org/api/v2/projects", params=dict(format="json", rows=500, os=os_, fl=fl, regionname_exact=reg)).json()
            p = list((j.get("projects") or {}).values())
            allp += p
            if len(p) < 500: break
            os_ += 500
    for p in allp:
        y = (p.get("boardapprovaldate") or "")[:4]
        if y >= "2015":
            c = coverage.setdefault(y, [0, 0]); c[0] += 1
            if sec(p, 1).get("Name"): c[1] += 1
    good = [y for y, (n, s) in coverage.items() if n and s / n >= 0.8]
    last = max(good) if good else "2023"
    years, ctry, fossil, accp, bysec = {}, {}, [], [], {}
    for p in allp:
        y = (p.get("boardapprovaldate") or "")[:4]
        if not ("2015" <= y <= last) or p.get("status") == "Dropped": continue
        T = num(p.get("totalcommamt"))
        if not T: continue
        e = [0.0]*5
        for i in range(1, 6):
            s = sec(p, i)
            k = wb_cat(s.get("Name") or "")
            if k is not None:
                e[k] += T * (s.get("Percent") or 0) / 100
                bysec[s.get("Name")] = bysec.get(s.get("Name"), 0) + T * (s.get("Percent") or 0) / 100
        es = sum(e)
        if not es: continue
        th = wb_access_theme(p["id"])
        if th is None: THEME_N["fallback"] += 1
        else: THEME_N["ok"] += 1
        acc0 = es if ACC.search(p["project_name"]) else 0.0     # conservative default until checked
        e, acc, st = apply_reg("World Bank", p["id"], es, e, acc0)
        es = sum(e)
        QUEUE.append(["World Bank", p["id"], p["project_name"].strip(), p.get("countryshortname"), int(y), [x/1e6 for x in e], acc/1e6, st])
        yy = years.setdefault(y, [0.0]*10)
        if th is not None: yy[9] += sum(e) * min(th, 100) / 100   # the Bank's own "Access to Energy" label
        for k in range(5): yy[k] += e[k]
        if st != "unverified": yy[8] += es
        if acc: yy[5] += acc; accp.append(["World Bank", p["project_name"], p.get("countryshortname"), int(y), round(acc/1e6), None, st])
        yy[6] += num(p.get("idacommamt")) * es / T; yy[7] += num(p.get("ibrdcommamt")) * es / T
        nm = norm(p.get("countryshortname") or "")
        ctry[nm] = ctry.get(nm, 0) + es
        if e[1] > 0:
            kind = "Oil & gas sector share in a budget-support loan" if "Development Policy" in (p.get("lendinginstr") or "") else "Fossil generation / oil & gas"
            fossil.append(["World Bank", p["project_name"], p.get("countryshortname"), int(y), round(e[1]/1e6), kind, st])
    years = {y: [round(v/1e6) for v in vals] for y, vals in sorted(years.items())}
    cov = {y: round(100*s/n) for y, (n, s) in sorted(coverage.items())}
    return dict(years=years, last=last, coverage=cov, themeCoded=THEME_N["ok"], themeFallback=THEME_N["fallback"], ctry={k: round(v/1e6) for k, v in ctry.items()}, bySector={k: round(v/1e6) for k, v in sorted(bysec.items(), key=lambda kv: -kv[1])}), fossil, accp

# ---------------- AfDB via IATI (d-portal) ----------------
def af_cls(t):
    if re.search(r"azito|ciprel|malicounda|\bLNG\b|\bgas power|\bgas\b(?! insulated)|\boil\b|refiner|petrol|coal|diesel|\bHFO\b|dual fuel", t, re.I): return 1
    if re.search(r"solar|wind|hydro|hidro|geotherm|renewable|desert[- ]to[- ]power|biomass|\bPV\b|kariba|bujagali|cahora|GETFIT|energy inclusion|energy access platform|LEAF|off-grid|dam\b", t, re.I): return 0
    if re.search(r"transmission|interconnect|distribution|cable|grid|\bline\b|substation|switchgear|kv\b|last mile|electri|river basin|access", t, re.I): return 2
    if re.search(r"reform|governance|institution|efficien|support|technical assistance|study|studies|capacity|policy|regulat|digiti|excellence|accelera", t, re.I): return 3
    return 4

I2N = {c[1]: c[2] for c in SSA}
def afdb_iati():
    j = get("https://d-portal.iatistandard.org/q.json", timeout=600, params={"from": "act,sector", "limit": "-1", "select": "aid,title,day_start,commitment,spend,sector_code,sector_percent", "reporting_ref": "XM-DAC-46002"}).json()
    rows = [x for x in j["rows"] if re.match(r"^(23|3226)", str(x["sector_code"])) and (x["day_start"] or 0) >= 16436]
    if len(rows) < 100: raise RuntimeError(f"d-portal returned only {len(rows)} AfDB energy rows; keeping last good data")
    years, ctry, fossil, accp = {}, {}, [], []
    tot = gen = spent = nos = mism = n = 0
    act_tot, done = {}, set()
    for x in rows: act_tot[x["aid"]] = act_tot.get(x["aid"], 0) + (x["commitment"] or 0) * ((x["sector_percent"] or 100) / 100) / 1e6
    this_year = datetime.date.today().year
    for x in rows:
        cc = x["aid"].split("-")[2]
        y = datetime.date(1970, 1, 1) + datetime.timedelta(days=x["day_start"])
        y = y.year
        if cc in NORTH2 or y > this_year: continue
        f = (x["sector_percent"] or 100) / 100
        t = re.sub(r"\s+", " ", x["title"]).strip()
        com = (x["commitment"] or 0) * f / 1e6; sp = (x["spend"] or 0) * f / 1e6
        k = af_cls(t)
        e0 = [0.0]*5; e0[k] = com
        if ("AfDB", x["aid"]) in REG:
            if x["aid"] in done: e0, com = [0.0]*5, 0.0      # already applied to the whole activity
            else: done.add(x["aid"]); com = act_tot[x["aid"]]; e0 = [0.0]*5; e0[k] = com
        e, acc, st = apply_reg("AfDB", x["aid"], com, e0, com if ACC.search(t) else 0.0)
        com = sum(e); k = max(range(5), key=lambda i: e[i]) if com else k
        QUEUE.append(["AfDB", x["aid"], t, I2N.get(cc, "Multi-country"), y, e, acc, st])
        yy = years.setdefault(str(y), [0.0]*8)
        for i in range(5): yy[i] += e[i]
        yy[6] += sp
        if st != "unverified": yy[7] += com
        if acc: yy[5] += acc; accp.append(["AfDB", re.sub(r"^[^-–]+[-–]\s*", "", t)[:90], I2N.get(cc, "Multi-country"), y, round(acc), round(sp), st])
        if COOK_RE.search(t): COOK_AF.append(["AfDB", re.sub(r"^[^-–]+[-–]\s*", "", t)[:90], I2N.get(cc, "Multi-country"), y, round(com), round(sp)])
        if e[1] > 0: fossil.append(["AfDB", re.sub(r"^[^-–]+[-–]\s*", "", t)[:90], I2N.get(cc, "Multi-country"), y, round(e[1]), "Fossil (verified from documents)" if st != "unverified" else "Fossil (title screen)", st])
        ctry[cc] = ctry.get(cc, 0) + com
        tot += com; spent += sp; n += 1
        if str(x["sector_code"]) == "23111": gen += com
        if not sp: nos += 1
        if str(x["sector_code"]) in ("23310", "23320") and k == 0: mism += 1
    for aid in done:
        r = REG.get(("AfDB", aid))
        if r and r["amount"] and act_tot.get(aid):
            AMT_CHK.append(["AfDB", aid, re.sub(r"^[^-–]+[-–]\s*", "", r.get("title") or aid)[:90], round(act_tot[aid], 1), r["amount"], r.get("source_url", "")])
    years = {y: [round(v) for v in vals] for y, vals in sorted(years.items())}
    gaps = dict(genericPct=round(100*gen/tot) if tot else None, mismatch=mism, spentPct=round(100*spent/tot) if tot else None, noSpendPct=round(100*nos/n) if n else None, total=round(tot), spent=round(spent))
    return dict(years=years, ctry={k: round(v) for k, v in ctry.items()}), fossil, accp, gaps


# ---------------- Clean cooking (granular) ----------------
SSA3 = [c[0] for c in SSA]
COOK_AF = []  # filled by afdb_iati(): AfDB energy items whose title mentions cooking
AMT_CHK = []  # AfDB: amount in IATI vs amount in the project's own documents (register)
COOK_RE = re.compile(r"cook|stove|\bLPG\b|biogas|e-?cooking|fuelwood|charcoal", re.I)

def cook_wdi():
    codes = ";".join(SSA3 + ["SSF"])
    out = {}
    for k, ind in [("t", "EG.CFT.ACCS.ZS"), ("u", "EG.CFT.ACCS.UR.ZS"), ("r", "EG.CFT.ACCS.RU.ZS")]:
        j = get(f"https://api.worldbank.org/v2/country/{codes}/indicator/{ind}?format=json&date=2015:2035&per_page=20000").json()
        for x in j[1] or []:
            if x["value"] is not None:
                out.setdefault(k, {}).setdefault(x["countryiso3code"], {})[int(x["date"])] = x["value"]
    years = sorted(y for y in out["t"]["SSF"] if all(y in out[k].get("SSF", {}) for k in "tur"))
    trend = dict(years=years, **{k: [round(out[k]["SSF"][y], 1) for y in years] for k in "tur"})
    ctry = {}
    for i3 in SSA3:
        t = out["t"].get(i3, {})
        if not t: continue
        y = max(t)
        ctry[i3] = dict(y=y, t=round(t[y]), u=round(out["u"].get(i3, {}).get(y, 0)) if out["u"].get(i3, {}).get(y) is not None else None,
                        r=round(out["r"].get(i3, {}).get(y, 0)) if out["r"].get(i3, {}).get(y) is not None else None)
    return trend, ctry

FUEL = {"CHARCOAL": "ch", "ELECTRICITY": "el", "KEROSENE": "ke", "GAS": "gas", "BIOMASS": "bio", "COAL": "coal"}
def who_fuels():
    base = "https://ghoapi.azureedge.net/api/"
    mil = get(base + "PHE_HHAIR_POP_CATEGORY_FUELS", params={"$filter": "TimeDim ge 2015 and Dim1 eq 'RESIDENCEAREATYPE_TOTL'"}).json()["value"]
    trend = {}
    for x in mil:
        if x["SpatialDim"] not in SSA3 or x.get("NumericValue") is None: continue
        f = FUEL.get(x["Dim2"].split("_")[-1])
        if f: d = trend.setdefault(x["TimeDim"], {}); d[f] = d.get(f, 0) + x["NumericValue"]
    years = sorted(trend)
    ly = years[-1]
    series = {f: [round(trend[y].get(f, 0), 1) for y in years] for f in FUEL.values()}
    pct = get(base + "PHE_HHAIR_PROP_POP_CATEGORY_FUELS", params={"$filter": f"TimeDim eq {ly}"}).json()["value"]
    ct = {}
    for x in pct:
        if x["SpatialDim"] not in SSA3 or x.get("NumericValue") is None: continue
        a = x["Dim1"].split("_")[-1][0]; f = FUEL.get(x["Dim2"].split("_")[-1])
        if f: ct.setdefault(x["SpatialDim"], {}).setdefault(a, {})[f] = round(x["NumericValue"], 1)
    return dict(years=years, series=series, year=ly, ctry=ct)

MTF = [("BDI","Burundi",2021),("ETH","Ethiopia",2017),("KEN","Kenya",2018),("LBR","Liberia",2017),("MGD","Madagascar",2019),("NER","Niger",2018),
       ("NGA","Nigeria",2018),("RWA","Rwanda",2016),("RWA2","Rwanda",2022),("STP","São Tomé and Príncipe",2018),("UGA","Uganda",2018),("ZMB","Zambia",2018)]
def mtf_cooking():
    res = []
    for code, name, yr in MTF:
        j = get(f"https://mtfenergyaccess.esmap.org/api/country/{code}/cs_aggr_tier").json()
        r = dict(code=code, name=name, year=yr)
        for d in j["datasets"]:
            r[d["label"].replace("Tier ", "t")] = [None if v is None else round(float(v), 1) for v in d["data"]]
        res.append(r)
    return res

def cook_finance():
    fl = "id,project_name,countryshortname,regionname,boardapprovaldate,totalcommamt,status"
    seen = {}
    for q in ["clean cooking", "cookstoves", "cookstove", "LPG cooking", "e-cooking"]:
        j = get("https://search.worldbank.org/api/v2/projects", params=dict(format="json", rows=500, qterm=q, fl=fl)).json()
        for p in (j.get("projects") or {}).values():
            if not isinstance(p, dict) or "Africa" not in str(p.get("regionname")): continue
            y = (p.get("boardapprovaldate") or "")[:4]
            if y < "2015" or p.get("status") == "Dropped": continue
            seen[p["id"]] = [p["id"], p["project_name"].strip(), p.get("countryshortname"), int(y), round(num(p.get("totalcommamt"))/1e6), p.get("status")]
    return sorted(seen.values(), key=lambda r: -r[4])

# ---------------- Climate Watch NDCs ----------------
def climatewatch():
    ids = "submission,submission_date,conditional_financial_requirements,btr"
    j = get("https://www.climatewatchdata.org/api/v1/ndcs", params={"indicators": ids}).json()
    out = {}
    for ind in j["indicators"]:
        for c in AF54:
            l = (ind.get("locations") or {}).get(c)
            if l:
                v = (l[0] if isinstance(l, list) else l).get("value")
                out.setdefault(c, {})[ind["slug"]] = v
    res = {}
    for c in AF54:
        o = out.get(c, {})
        cn = o.get("conditional_financial_requirements")
        try: cn = float(str(cn).replace("$", "").replace(",", ""))
        except Exception: cn = None
        res[c] = dict(ndc=o.get("submission") or "No Document Submitted", btr=bool(o.get("btr")) and "No Document" not in str(o.get("btr")), cn=cn)
    return res

def income_groups():
    """World Bank income classification for each SSA country."""
    j = get("https://api.worldbank.org/v2/country", params={"format": "json", "per_page": 400}).json()
    want = {c[0] for c in SSA}
    return {c["id"]: c["incomeLevel"]["value"] for c in j[1] if c["id"] in want}

NDC_DOCS = ["third_ndc", "second_ndc", "revised_first_ndc", "first_ndc", "indc"]
NDC_ACC = re.compile(r"access to (?:modern |clean |reliable |affordable |sustainable |improved )*(?:electricity|energy|power|clean cooking|cooking)|(?:energy|electricity) access|universal access to (?:electricity|energy|modern energy|clean)|rural electrification|household electrification|electrification rate|clean cooking|cleaner cooking|improved (?:cook ?stoves|stoves)|efficient (?:cook ?stoves|stoves)|solar home systems?|mini-?grids?|off-grid|households? (?:connected|connections)|acc[eè]s (?:à|a) l['’ ]?(?:[ée]lectricit[ée]|[ée]nergie)|[ée]lectrification rurale|cuisson propre|foyers am[ée]lior[ée]s|acesso (?:à|a) (?:energia|electricidade|eletricidade)", re.I)
def ndc_access():
    """Reads the text of each country's latest NDC (Climate Watch) and screens it for energy access.
    'mentioned' is automatic; 'target' (linked to an access target) needs a quote in manual/ndc_access.csv."""
    from concurrent.futures import ThreadPoolExecutor
    man = {}
    try:
        for r in csv.DictReader(open(ROOT / "manual" / "ndc_access.csv", encoding="utf-8")): man[r["iso"]] = r
    except FileNotFoundError: pass
    def one(c):
        try:
            a = get(f"https://www.climatewatchdata.org/api/v1/ndcs/{c}/text", timeout=120).json()
        except Exception:
            return c, None
        d = None
        for t in NDC_DOCS:
            d = next((x for x in a if x.get("document_type") == t and x.get("language") == "EN"), None) or next((x for x in a if x.get("document_type") == t), None)
            if d: break
        if not d: return c, dict(lvl=None, doc=None)
        txt = re.sub(r"\s+", " ", __import__("html").unescape(re.sub(r"<[^>]+>", " ", d.get("html") or "")))
        hits = [m.group(0) for m in NDC_ACC.finditer(txt)]
        out = dict(lvl="mentioned" if hits else "none", doc=d["document_type"], n=len(hits))
        m = man.get(c)
        if m and m.get("level") == "target":
            if m.get("document") == d["document_type"]:
                out.update(lvl="target", q=m.get("quote", ""), by=m.get("checked_by", ""), on=m.get("checked_on", ""), cov=m.get("covers", ""), pm=m.get("pace_metric", ""), tp=float(m["target_pct"]) if m.get("target_pct") else None, ty=int(m["target_year"]) if m.get("target_year") else None, sm=m.get("summary", ""))
            else:
                out["note"] = "A newer NDC has been published since the access target was recorded; review pending."
        return c, out
    with ThreadPoolExecutor(6) as ex:
        res = dict(ex.map(one, [c[0] for c in SSA]))
    if sum(1 for v in res.values() if v) < 30: raise RuntimeError("Climate Watch NDC text unavailable for most countries")
    return {k: v for k, v in res.items() if v}

# ---------------- AfDB Mission 300 tracker ----------------
def afdb_m300():
    r = get("https://mapafrica.afdb.org/api/results/m300/all.json").json()
    G = [x for x in r if x.get("Global/Milestone") == "Global"]
    ppl = "People provided with access to electricity"
    mode, conn, P = {}, {}, {}
    for x in G:
        d = x.get("Expected/Delivered") == "Delivered"
        if d and x.get("Sub-Sub-indicators") == "Total": mode[x["Sub-indicators"]] = mode.get(x["Sub-indicators"], 0) + (x.get(ppl) or 0)
        if d and x.get("Sub-indicators") == "Total": conn[x["Sub-Sub-indicators"]] = conn.get(x["Sub-Sub-indicators"], 0) + (x.get("Number of electricity connections") or 0)
        if x.get("Sub-indicators") == "Total" and x.get("Sub-Sub-indicators") == "Total":
            p = P.setdefault(x["Project Code"], [x["Country"], re.sub(r"^[^-–]+[-–]\s*", "", x["Project name"])[:90], 0, 0, 0, datetime.datetime.utcfromtimestamp(x["Approval Date"]/1000).year if x.get("Approval Date") else None])
            v = x.get(ppl) or 0
            if d: p[2] = max(p[2], round(v))
            else: p[3] = max(p[3], round(v))
            p[4] = max(p[4], round((x.get("BANK's Financing [ADB/ADF/NTF]") or 0)/1e6))
    ps = [p for p in P.values() if p[2] or p[3]]
    delivered = sum(p[2] for p in ps); expected = sum(p[3] for p in ps)
    pre = sum(p[2] for p in ps if p[5] and p[5] < 2023)
    return dict(asof=TODAY, connected=round(delivered), expected=round(expected), projects=len(ps), finance=sum(p[4] for p in ps),
                ongrid=round(mode.get("On-grid", 0)), offgrid=round(mode.get("Off-grid", 0)), minigrid=round(mode.get("Mini-grid", 0)),
                connHH=round(conn.get("Households", 0)), connBiz=round(conn.get("Businesses", 0)), connPub=round(conn.get("Public services", 0)),
                prePct=round(100*pre/delivered) if delivered else None, list=sorted(ps, key=lambda p: -p[3]))

# ---------------- World Bank Group Mission 300 portal (Power BI) ----------------
def mnum(s):
    s = s.replace(",", "").strip()
    m = 1e6 if s.endswith("M") else 1e3 if s.endswith("K") else 1
    return round(float(s.rstrip("MK")) * m)

def wbg_m300():
    from playwright.sync_api import sync_playwright
    res = {"asof": TODAY}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1400, "height": 1000})
        pg.goto("https://www.worldbank.org/ext/en/energizingafrica/progress-portal", wait_until="domcontentloaded", timeout=120000)
        pg.wait_for_selector("iframe[src*='powerbi']", state="attached", timeout=90000)
        src = pg.locator("iframe[src*='powerbi']").first.get_attribute("src")
        pg.goto(src, wait_until="domcontentloaded", timeout=120000)
        pg.wait_for_function("document.body.innerText.includes('People connected since')", timeout=90000); pg.wait_for_timeout(5000)
        t = pg.inner_text("body")
        m = re.search(r"([\d.]+)\s*Million\s*\n+\s*People connected since", t)
        res["connected"] = round(float(m.group(1)) * 1e6)
        d = re.search(r"Data as of ([A-Za-z]+ \d{4})", t); res["dataAsOf"] = d.group(1) if d else None
        fy = re.findall(r"(?m)^\s*(FY\d\d)\s*$", t)
        vals = re.findall(r"(?m)^\s*(\d+)M\s*$", t)
        # bar labels appear after the axis; the last value is the total
        if fy and len(vals) >= len(fy) + 1:
            v = [int(x) for x in vals[-(len(fy)+1):-1]]
            res["byFY"] = [[f, x] for f, x in zip(fy, v)]
        def growth(g):
            for key, lab in [("biz", "Businesses provided with access to electricity"), ("social", "Social and public institutions provided with access to electricity")]:
                m = re.search(r"([\d,]+)\n" + re.escape(lab), g)
                if m: res[key] = int(m.group(1).replace(",", ""))
        def cofin(f):
            m = re.search(r"\n([\d.]+)\n\nTop Co-financiers", f)
            if m: res["cofinBn"] = float(m.group(1))
        def projects(_):
            vp = pg.locator(".mid-viewport").first
            vp.evaluate("e => e.scrollTop = 0"); pg.wait_for_timeout(1500)
            chunks = []
            for _i in range(80):
                chunks.append(vp.inner_text())
                before = vp.evaluate("e => e.scrollTop")
                vp.evaluate("e => e.scrollTop += 350"); pg.wait_for_timeout(900)
                if vp.evaluate("e => e.scrollTop") == before: break
            merged = chunks[0].split("\n")
            for c in chunks[1:]:
                a = c.split("\n"); k = 0
                for o in range(min(len(a), len(merged)), 0, -1):
                    if a[:o] == merged[-o:]: k = o; break
                merged += a[k:]
            L = [x.strip() for x in merged if x.strip()]
            rows = []; i = 0
            while i + 3 < len(L):
                c, p, a, tg = L[i:i+4]
                if re.fullmatch(r"[\d.,]+[MK]?", a) and re.fullmatch(r"[\d.,]+[MK]?", tg):
                    rows.append([norm(c), p, mnum(a), mnum(tg)]); i += 4
                else:
                    i += 1
            if len(rows) > 20: res["projects"] = rows
        def compacts():
            pg.goto("https://www.worldbank.org/ext/en/energizingafrica/national-energy-compacts", wait_until="domcontentloaded", timeout=120000)
            pg.wait_for_timeout(6000)
            ct = pg.inner_text("main")
            comp = {}
            for m in re.finditer(r"\n([A-Z][^\n]{2,40})\n\n([A-Z][a-z]+ \d{4})\n\nDownload(\n\nProgress)?", ct):
                comp[norm(m.group(1))] = m.group(2)[:3] + " " + m.group(2)[-4:] + ("*" if m.group(3) else "")
            if len(comp) > 10: res["compacts"] = comp
        def tab(name):
            pg.evaluate("""n => { const els = [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim() === n);
                const el = els[els.length - 1]; if (!el) throw new Error('tab not found: ' + n);
                el.dispatchEvent(new MouseEvent('click', {bubbles: true})); }""", name)
            pg.wait_for_timeout(9000)
            return pg.inner_text("body")
        def part(fn):
            try: fn()
            except Exception as e: print("wbg_m300 part failed:", e)
        part(lambda: growth(tab("Powering Growth")))
        part(lambda: cofin(tab("Financing & Mobilization")))
        part(lambda: projects(tab("Project Overview")))
        part(compacts)
        b.close()
    if "connected" not in res: raise RuntimeError("headline not found")
    return res

# ---------------- Independent checks on MDB figures ----------------
CRS_URL = ("https://sdmx.oecd.org/dcd-public/rest/data/OECD.DCD.FSD,DSD_CRS@DF_CRS,1.7/"
           "5WB001+5WB002+5AFDB001+5AFDB002.F6.230.100+14._T._T.C+D.V._T..USD")
def oecd_crs():
    """OECD Creditor Reporting System: energy (sector 230) commitments and disbursements to Sub-Saharan Africa, US$ m current."""
    t = get(CRS_URL, timeout=300, params={"startPeriod": "2015", "dimensionAtObservation": "AllDimensions", "format": "csvfile"}).text
    out = {"wb": {"C": {}, "D": {}}, "af": {"C": {}, "D": {}}}
    for r in csv.DictReader(io.StringIO(t)):
        b = "wb" if r["DONOR"].startswith("5WB") else "af"
        d = out[b][r["FLOW_TYPE"]]
        d[r["TIME_PERIOD"]] = round(d.get(r["TIME_PERIOD"], 0) + float(r["OBS_VALUE"] or 0) * 10 ** (int(r.get("UNIT_MULT") or 6) - 6), 1)
    if not out["wb"]["C"]: raise RuntimeError("no CRS rows")
    return out

def pct(a, b): return None if not b else round(100 * (a - b) / b, 1)
def st(d, tol=10): return "unverified" if d is None else ("match" if abs(d) <= tol else "discrepancy")
def build_checks(D):
    C = []
    m = D.get("m300", {}); w = m.get("wbg", {}); a = m.get("afdb", {})
    def add(**k): C.append(k)
    if w.get("connected") and w.get("projects"):
        s = sum(p[2] for p in w["projects"]); d = pct(w["connected"], s)
        add(area="Mission 300", claim="World Bank Group: people connected (headline)", mdb=w["connected"], mdbSrc="WBG Mission 300 Progress Portal, headline",
            ind=s, indSrc=f"Sum of the {len(w['projects'])} project results on the same portal", unit="people", diff=d, status=st(d, 5),
            note="Tests whether the headline adds up to the project-level results the Bank publishes. It does not test the project results themselves.")
    if w.get("connected") and w.get("byFY"):
        s = sum(x[1] for x in w["byFY"]) * 1e6; d = pct(w["connected"], s)
        add(area="Mission 300", claim="World Bank Group: people connected (headline)", mdb=w["connected"], mdbSrc="WBG Mission 300 Progress Portal, headline",
            ind=s, indSrc="Sum of the fiscal-year bars on the same portal (rounded to millions)", unit="people", diff=d, status=st(d, 5), note="Internal consistency.")
    if a.get("connected") and a.get("ongrid") is not None:
        s = (a.get("ongrid") or 0) + (a.get("offgrid") or 0) + (a.get("minigrid") or 0); d = pct(a["connected"], s)
        add(area="Mission 300", claim="AfDB: people connected (headline)", mdb=a["connected"], mdbSrc=f"AfDB Mission 300 tracker, read {a.get('asof')}",
            ind=s, indSrc="Sum of on-grid, off-grid and mini-grid on the same tracker", unit="people", diff=d, status=st(d, 5), note="Internal consistency.")
    if a.get("connected") and a.get("connHH"):
        r = a["connected"] / a["connHH"]
        add(area="Mission 300", claim="AfDB: people counted per household connection", mdb=round(r, 1), mdbSrc="AfDB tracker: people connected ÷ household connections",
            ind="3.5–6.5", indSrc="Plausible range for average household size in Sub-Saharan Africa (UN DESA household size data)", unit="people per connection", diff=None,
            status="match" if 3.5 <= r <= 6.5 else "discrepancy",
            note="Business and public connections are a small share. A ratio well above household size would suggest people are counted generously.")
    crs = D.get("crs")
    for b, nm, ind in (("wb", "World Bank (IDA + IBRD)", "Projects API (sector percentages × commitment, by approval year)"), ("af", "AfDB Group (AfDB + ADF)", "AfDB IATI reports (energy CRS codes, by activity start year)")):
        if not crs: break
        yrs = D.get(b, {}).get("years", {}); oc = crs[b]["C"]
        both = sorted(y for y in yrs if y in oc and sum(yrs[y][:5]) > 0)
        if both:
            tr = sum(sum(yrs[y][:5]) for y in both); oe = sum(oc[y] for y in both); d = pct(tr, oe)
            add(area="Energy finance", claim=f"{nm}: energy commitments to Sub-Saharan Africa, {both[0]}–{both[-1]}", mdb=round(tr), mdbSrc=f"Bank's own data: {ind}",
                ind=round(oe), indSrc="OECD Creditor Reporting System, sector 230 Energy, ODA + other official flows, commitments", unit="US$ m", diff=d, status=st(d),
                note="Year-by-year figures differ because the bank and the OECD date commitments differently; the multi-year total is the fair test. The OECD figure covers concessional and non-concessional sovereign flows; private-sector loans may be reported differently.",
                years={y: [round(sum(yrs[y][:5])), round(oc[y])] for y in both})
        cs, ds = sum(crs[b]["C"].values()), sum(crs[b]["D"].values())
        if cs:
            add(area="Energy finance", claim=f"{nm}: share of energy commitments actually disbursed, 2015 on", mdb=None, mdbSrc="",
                ind=round(100 * ds / cs), indSrc="OECD CRS: disbursements ÷ commitments, same years", unit="%", diff=None, status="info",
                note="Approvals are not money spent. Disbursements lag commitments by several years, so this ratio is a pace indicator, not a verdict.")
    if not AMT_CHK:   # AfDB pull failed this week: keep last week's project-amount findings
        C += [c for c in (D.get("checks") or []) if c.get("area") == "Project amounts"]
    for b, aid, t, iati, doc, url in AMT_CHK:
        d = pct(iati, doc)
        if d is not None and abs(d) > 10:
            add(area="Project amounts", claim=f"AfDB: {t}", mdb=iati, mdbSrc="AfDB IATI report (energy share)", ind=doc, indSrc="Project's own page or appraisal report", url=url,
                unit="US$ m", diff=d, status="discrepancy", note="The tracker uses the amount from the project documents.")
    nf = ROOT / "data" / "nightlights.json"
    if nf.exists() and w.get("projects"):
        NL = json.loads(nf.read_text()); I2 = {r["iso"]: r["name"] for r in D.get("rows", [])}
        cl = {}
        for c, p_, ach, tgt in w["projects"]: cl[c] = cl.get(c, 0) + ach
        for iso, s in sorted(NL.get("ctry", {}).items(), key=lambda kv: -cl.get(I2.get(kv[0]), 0)):
            nm = I2.get(iso, iso); c = cl.get(nm, 0)
            if c < 500000 or s.get("solChg") is None: continue
            flag = s["solChg"] < 2 and s["newlit"] < 1000
            add(area="Night-time lights", claim=f"{nm}: {c/1e6:.1f}m people connected (World Bank Group, Mission 300 projects)", mdb=c, mdbSrc="WBG Mission 300 portal, sum of project rows",
                ind=f"{s['solChg']:+.1f}% lights; {s['newlit']:,} newly lit pixels (~{s['newlitKm2']:,} km²)", indSrc=f"NASA Black Marble annual night lights, {NL['base']} vs {NL['latest']}",
                url="https://blackmarble.gsfc.nasa.gov/", unit="people", diff=None, status="query" if flag else "info",
                note="Grid connections should brighten settlements; solar home systems and lanterns are mostly invisible from space, and gas flares, conflict or power cuts also move the lights. A claim of over 0.5m people with flat lights and few newly lit areas needs an explanation." )

    mf = ROOT / "manual" / "independent_checks.csv"
    if mf.exists():
        for r in csv.DictReader(mf.open(encoding="utf-8")):
            try:
                mv, iv = float(r["mdb_value"]), float(r["independent_value"]); d = pct(mv, iv)
            except Exception:
                mv, iv, d = r.get("mdb_value"), r.get("independent_value"), None
            if r.get("status") in ("unverified", "query", "info"): d = None
            add(area=r.get("area") or "Other", claim=r["claim"], mdb=mv, mdbSrc=r.get("mdb_source", ""), ind=iv, indSrc=r.get("independent_source", ""), url=r.get("url", ""),
                unit=r.get("unit", ""), diff=d, status=(r.get("status") or st(d)), note=f"{r.get('note','')} Checked by {r.get('checked_by','')} on {r.get('checked_on','')}.".strip())
    return C

# ---------------- assemble ----------------
def main():
    prev = json.loads(OUT.read_text()) if OUT.exists() else {}
    D = dict(prev); meta = dict(prev.get("meta", {})); errors = []
    def run(key, fn):
        try:
            v = fn(); meta[key] = {"updated": TODAY, "ok": True}; return v
        except Exception as e:
            traceback.print_exc(); errors.append(f"{key}: {e}")
            meta[key] = {**meta.get(key, {}), "ok": False, "lastError": str(e)[:200], "tried": TODAY}
            return None
    w = run("wdi", wdi)
    if w: D["acc"], D["_ctryAcc"] = w
    wb = run("wbProjects", wb_projects)
    if wb: D["wb"], D["_wbFossil"], D["_wbAcc"] = wb
    af = run("afdbIati", afdb_iati)
    if af: D["af"], D["_afFossil"], D["_afAcc"], D["gaps"] = af
    cw = run("climateWatch", climatewatch)
    if cw: D["ndc"] = cw
    na = run("ndcAccess", ndc_access)
    if na: D["ndcAcc"] = na
    ig = run("incomeGroups", income_groups)
    if ig: D["income"] = ig
    ck = D.setdefault("cook", {})
    cw_ = run("cookWdi", cook_wdi)
    if cw_: ck["trend"], ck["ctry"] = cw_
    wf = run("whoFuels", who_fuels)
    if wf: ck["fuels"] = wf
    mt = run("mtfCooking", mtf_cooking)
    if mt: ck["mtf"] = mt
    cf = run("cookFinance", cook_finance)
    if cf is not None:
        ck["finWb"] = cf
        if af: ck["finAf"] = COOK_AF
    am = run("afdbM300", afdb_m300)
    if am: D.setdefault("m300", {})["afdb"] = am
    # manual entry fallback: used when newer than the last automatic read
    mf = ROOT / "manual" / "afdb_m300.json"
    if mf.exists():
        try:
            man = {k: v for k, v in json.loads(mf.read_text()).items() if not k.startswith("_")}
            cur = D.setdefault("m300", {}).get("afdb", {})
            if man.get("asof", "") > cur.get("asof", ""):
                D["m300"]["afdb"] = {**cur, **man, "manual": True}
                meta["afdbM300"] = {**meta.get("afdbM300", {}), "manual": man["asof"]}
        except Exception as e:
            errors.append(f"afdbM300 manual file: {e}")
    wm = run("wbgM300", wbg_m300)
    if wm:
        old = D.setdefault("m300", {}).get("wbg", {})
        D["m300"]["wbg"] = {**old, **wm}
    # verification summary and queue (only when this week's finance pulls worked)
    if QUEUE:
        qf = ROOT / "verification" / "queue.csv"
        old, had = {}, qf.exists()
        if had:
            for r in csv.DictReader(qf.open(encoding="utf-8")): old[(r["bank"], r["id"])] = r
        M = {}
        for b, pid, t, c, y, e, ac, st in QUEUE:
            m = M.setdefault((b, pid), [b, pid, t, c, y, [0.0]*5, 0.0, st])
            m[5] = [a+b_ for a, b_ in zip(m[5], e)]; m[6] += ac
        rows_ = []
        for b, pid, t, c, y, e, ac, st in M.values():
            amt = round(sum(e), 1)
            if amt <= 0: continue
            sh = [round(100*v/sum(e)) for v in e]; ac = round(100*ac/sum(e))
            o = old.get((b, pid))
            first = o["first_seen"] if o else TODAY
            changed = "yes" if o and abs(float(o["amount_usd_m"] or 0) - amt) > 0.5 and st != "unverified" else ""
            rows_.append([b, pid, t, c, y, amt, *sh, ac, st, first, changed])
        got = {r[0] for r in rows_}
        for (b, pid), o in old.items():          # keep last week's rows for a bank whose pull failed
            if b not in got:
                rows_.append([o["bank"], o["id"], o["title"], o["country"], int(o["year"]), float(o["amount_usd_m"]), *[int(o[k]) for k in ("renewable_pct","fossil_pct","grid_pct","policy_pct","unclear_pct")], int(o["access_pct"]), o["status"], o["first_seen"], o["amount_changed_since_check"]])
        rows_.sort(key=lambda r: (r[12] != "unverified", -r[5]))
        with qf.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["bank","id","title","country","year","amount_usd_m","renewable_pct","fossil_pct","grid_pct","policy_pct","unclear_pct","access_pct","status","first_seen","amount_changed_since_check"]); w.writerows(rows_)
        V = {}
        for bank in ("World Bank", "AfDB"):
            q = [r for r in rows_ if r[0] == bank]
            tot = sum(r[5] for r in q) or 1
            V[bank] = dict(checked=round(100*sum(r[5] for r in q if r[12] != "unverified")/tot), confirmed=round(100*sum(r[5] for r in q if r[12] == "confirmed")/tot),
                           n=len(q), nChecked=sum(1 for r in q if r[12] != "unverified"), newThisWeek=sum(1 for r in q if r[13] == TODAY and r[12] == "unverified") if had else 0)
        W2N = {c[3]: c[2] for c in SSA}
        cf = {}
        for r in rows_:
            nm = W2N.get(r[3], norm(r[3] or ""))
            if nm not in NAMES: continue
            v = cf.setdefault(nm, [0.0, 0.0, 0.0])
            v[0] += r[5]; v[1] += r[5] * r[11] / 100
            if r[12] != "unverified": v[2] += r[5]
        D["ctryFin"] = {k: [round(a), round(b), round(c)] for k, (a, b, c) in cf.items()}
        meta["verify"] = {"updated": TODAY, "ok": True}
        D["verify"] = dict(asof=TODAY, **{("wb" if k == "World Bank" else "af"): v for k, v in V.items()})
    crs = run("oecdCrs", oecd_crs)
    if crs: D["crs"] = crs
    D["checks"] = build_checks(D); D["checksAsof"] = TODAY
    # derived blocks
    fos = (D.get("_wbFossil") or []) + (D.get("_afFossil") or [])
    D["fossil"] = sorted(fos, key=lambda r: -r[4])[:60]
    D["accp"] = sorted((D.get("_wbAcc") or []) + (D.get("_afAcc") or []), key=lambda r: -r[4])[:60]
    comp = D.get("m300", {}).get("wbg", {}).get("compacts", {})
    rows = []
    ca = D.get("_ctryAcc", {}); wbc = D.get("wb", {}).get("ctry", {}); afc = D.get("af", {}).get("ctry", {}); nd = D.get("ndc", {})
    for i3, i2, nm, wbn in SSA:
        a = ca.get(i3, {}); n = nd.get(i3, {})
        rows.append(dict(iso=i3, name=nm, a15=a.get("a15"), a24=a.get("aL"), aY=a.get("aY"), c15=a.get("c15"), c24=a.get("cL"), r24=a.get("rL"), u24=a.get("uL"), pop=a.get("pop"),
                         wb=wbc.get(nm, 0) or wbc.get(norm(wbn), 0), af=afc.get(i2, 0), ndc=n.get("ndc", ""), btr=n.get("btr", False), cn=n.get("cn"), cp=comp.get(nm, "")))
    D["rows"] = rows
    D["tiles"] = [[c, nd.get(c, {}).get("ndc", ""), nd.get(c, {}).get("btr", False)] for c in sorted(AF54)]
    meta["run"] = TODAY; meta["errors"] = errors
    D["meta"] = meta
    OUT.write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")))
    print("done; errors:", errors)

if __name__ == "__main__":
    main()
