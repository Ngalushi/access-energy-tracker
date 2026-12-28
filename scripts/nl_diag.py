"""One-off diagnostic for the night-lights download (prints no secrets)."""
import os, json, base64, time, requests
t = (os.environ.get("EARTHDATA_TOKEN") or "").strip()
p = t.split(".")[1]; p += "=" * (-len(p) % 4)
c = json.loads(base64.urlsafe_b64decode(p))
print("token type:", c.get("type"), "| issuer:", c.get("iss"), "| expires:", time.strftime("%Y-%m-%d", time.gmtime(c.get("exp", 0))), "| expired:", c.get("exp", 0) < time.time())
uid = c.get("uid")
r = requests.get(f"https://urs.earthdata.nasa.gov/api/users/{uid}", headers={"Authorization": f"Bearer {t}"}, timeout=60)
print("EDL profile with token:", r.status_code)
f = "allData/5200/VNP46A4/2023/001/VNP46A4.A2023001.h16v06.002.2025161112813.h5"
for name, url in [("archive", f"https://ladsweb.modaps.eosdis.nasa.gov/archive/{f}"), ("api v2", f"https://ladsweb.modaps.eosdis.nasa.gov/api/v2/content/archives/{f}")]:
    r = requests.get(url, headers={"Authorization": f"Bearer {t}"}, allow_redirects=False, stream=True, timeout=120)
    print(name, r.status_code, r.headers.get("location", "")[:160].split("?")[0], r.headers.get("content-type"), next(r.iter_content(8), b"")[:8])
u = f"https://ladsweb.modaps.eosdis.nasa.gov/profiles/licenses/archive/{f}"
r = requests.get(u, headers={"Authorization": f"Bearer {t}"}, allow_redirects=False, timeout=120)
print("licenses", r.status_code, r.headers.get("location", "")[:200].split("?")[0], "| set-cookie:", bool(r.headers.get("set-cookie")), "| body:", r.text[:300].replace(t, "<token>"))
r = requests.get("https://ladsweb.modaps.eosdis.nasa.gov/api/v2/profile", headers={"Authorization": f"Bearer {t}"}, allow_redirects=False, timeout=60)
print("laads profile", r.status_code, r.headers.get("location", "")[:120].split("?")[0], r.text[:200].replace(t, "<token>").replace(str(uid), "<user>"))
