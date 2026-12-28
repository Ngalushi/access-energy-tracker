"""Night-time lights check for Mission 300 claims.

Compares NASA Black Marble annual night-time lights (VNP46A4, VIIRS, 15 arc-second grid)
for the year before Mission 300 began (2023) with the latest full year, country by country,
for Sub-Saharan countries with Mission 300 connection claims.

Needs a NASA Earthdata token in the EARTHDATA_TOKEN environment variable.
Writes data/nightlights.json. Skips the work if the latest year is already computed
(pass --force to recompute).
"""
import json, os, sys, math, datetime, pathlib, tempfile
import numpy as np, requests, h5py
from matplotlib.path import Path

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "nightlights.json"
BASE = "https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5200/VNP46A4"
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
BASE_YEAR = 2023
DARK, LIT = 0.5, 1.0          # nW/cm²/sr: below DARK = unlit, at or above LIT = lit
N = 2400                      # pixels per 10° tile side
UA = {"User-Agent": "energy-tracker-bot/1.0"}
FIELD = "HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields/AllAngle_Composite_Snow_Free"
FIX = {"SDS": "SSD"}

def listing(path):
    r = requests.get(f"{BASE}/{path}.json", headers=UA, timeout=120); r.raise_for_status()
    return [c["name"] for c in r.json()["content"]]

def countries(isos):
    g = requests.get(NE, headers=UA, timeout=120).json()
    out = {}
    for f in g["features"]:
        p = f["properties"]; iso = p.get("ISO_A3") if p.get("ISO_A3") not in (None, "-99") else p.get("ADM0_A3")
        iso = FIX.get(iso, iso)
        if iso not in isos: continue
        geom = f["geometry"]; polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        out[iso] = [np.array(pl[0]) for pl in polys]          # outer rings only
    return out

def tiles_for(rings):
    t = set()
    for r in rings:
        x0, y0 = r.min(0); x1, y1 = r.max(0)
        for h in range(int((x0 + 180) // 10), int((x1 + 180) // 10) + 1):
            for v in range(int((90 - y1) // 10), int((90 - y0) // 10) + 1):
                t.add((h, v))
    return t

class EDSession(requests.Session):
    """Keep the Earthdata token on redirects between LAADS and Earthdata Login (requests drops it by default)."""
    HOSTS = ("ladsweb.modaps.eosdis.nasa.gov", "urs.earthdata.nasa.gov")
    def rebuild_auth(self, prepared, response):
        host = requests.utils.urlparse(prepared.url).hostname
        if host not in self.HOSTS: prepared.headers.pop("Authorization", None)
S = EDSession()

def read_tile(year, h, v, token, files):
    name = next((f for f in files if f".h{h:02d}v{v:02d}." in f), None)
    if not name: return None
    with tempfile.NamedTemporaryFile(suffix=".h5") as tmp:
        with S.get(f"{BASE}/{year}/001/{name}", headers={**UA, "Authorization": f"Bearer {token}"}, stream=True, timeout=600) as r:
            if r.status_code >= 400:
                body = r.text[:600].replace(token, "<token>")
                raise RuntimeError(f"download refused: {r.status_code} at {r.url.split('?')[0]}; history {[ (h.status_code, h.url.split('?')[0]) for h in r.history]}; body: {body}")
            first = b""
            for chunk in r.iter_content(1 << 20):
                if not first: first = chunk[:400]
                tmp.write(chunk)
        tmp.flush()
        if not first.startswith(b"\x89HDF"):
            raise RuntimeError(f"not an HDF5 file: status {r.status_code}, url {r.url.split('?')[0]}, history {[h.status_code for h in r.history]}, type {r.headers.get('content-type')}, starts {first[:300]!r}")
        with h5py.File(tmp.name, "r") as f:
            d = f[FIELD]; a = d[()].astype("float32")
            fill = d.attrs.get("_FillValue"); sc = d.attrs.get("scale_factor"); off = d.attrs.get("add_offset")
            if fill is not None: a[d[()] == np.array(fill).ravel()[0]] = np.nan
            if sc is not None: a *= float(np.array(sc).ravel()[0])
            if off is not None: a += float(np.array(off).ravel()[0])
    return a

def main(force=False):
    raw = os.environ.get("EARTHDATA_TOKEN") or ""
    token = raw.strip().strip('"').strip("'")
    if token.lower().startswith("bearer "): token = token[7:].strip()
    if not token: sys.exit("EARTHDATA_TOKEN not set")
    print(f"token: length {len(token)}, parts {len(token.split('.'))}, trimmed {len(raw) - len(token)} characters")
    D = json.loads((ROOT / "data.json").read_text())
    SSA = {r["name"]: r["iso"] for r in D["rows"]}
    claims = {}
    for c, p, ach, tgt in D.get("m300", {}).get("wbg", {}).get("projects", []):
        if c in SSA: claims[SSA[c]] = claims.get(SSA[c], 0) + ach
    isos = {i for i, v in claims.items() if v >= 200000}
    years = [int(y) for y in listing("") if y.isdigit()]
    latest = max(years)
    prev = json.loads(OUT.read_text()) if OUT.exists() else {}
    if prev.get("latest") == latest and not force and set(prev.get("ctry", {})) >= isos:
        print("nightlights: up to date for", latest); return
    geo = countries(isos)
    need = {}
    for iso, rings in geo.items():
        for t in tiles_for(rings): need.setdefault(t, []).append(iso)
    files = {y: listing(f"{y}/001") for y in (BASE_YEAR, latest)}
    acc = {iso: dict(sol0=0.0, sol1=0.0, lit0=0, lit1=0, newlit=0, newlitKm2=0.0, px=0) for iso in geo}
    for (h, v), isos_t in sorted(need.items()):
        a0 = read_tile(BASE_YEAR, h, v, token, files[BASE_YEAR])
        a1 = read_tile(latest, h, v, token, files[latest]) if a0 is not None else None
        if a0 is None or a1 is None: continue
        lon0, lat0 = -180 + 10 * h, 90 - 10 * v
        lat = lat0 - (np.arange(N) + 0.5) * 10 / N; lon = lon0 + (np.arange(N) + 0.5) * 10 / N
        LO, LA = np.meshgrid(lon, lat)
        pts = np.column_stack([LO.ravel(), LA.ravel()])
        kmpx = (463.3 / 1000) ** 2 * np.cos(np.radians(LA))
        for iso in isos_t:
            m = np.zeros(N * N, bool)
            for r in geo[iso]:
                x0, y0 = r.min(0); x1, y1 = r.max(0)
                bb = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1)
                if bb.any():
                    idx = np.where(bb)[0]
                    m[idx[Path(r).contains_points(pts[idx])]] = True
            m = m.reshape(N, N) & ~np.isnan(a0) & ~np.isnan(a1)
            if not m.any(): continue
            b, c = a0[m], a1[m]
            s = acc[iso]
            s["sol0"] += float(np.clip(b, 0, None).sum()); s["sol1"] += float(np.clip(c, 0, None).sum())
            s["lit0"] += int((b >= LIT).sum()); s["lit1"] += int((c >= LIT).sum())
            nl = (b < DARK) & (c >= LIT)
            s["newlit"] += int(nl.sum()); s["newlitKm2"] += float(kmpx[m][nl].sum()); s["px"] += int(m.sum())
        print("tile", h, v, "done")
    for iso, s in acc.items():
        s["solChg"] = round(100 * (s["sol1"] - s["sol0"]) / s["sol0"], 1) if s["sol0"] else None
        s["litChg"] = round(100 * (s["lit1"] - s["lit0"]) / s["lit0"], 1) if s["lit0"] else None
        s["newlitKm2"] = round(s["newlitKm2"]); s["sol0"] = round(s["sol0"]); s["sol1"] = round(s["sol1"])
    out = dict(asof=datetime.date.today().isoformat(), product="NASA Black Marble VNP46A4 (annual, snow-free, all angles), collection 5200",
               base=BASE_YEAR, latest=latest, dark=DARK, lit=LIT, ctry=acc)
    OUT.parent.mkdir(exist_ok=True); OUT.write_text(json.dumps(out, indent=1))
    print("nightlights: wrote", len(acc), "countries")

if __name__ == "__main__":
    main(force="--force" in sys.argv)
