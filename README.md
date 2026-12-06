# ACCESS Energy Finance and Access Tracker

Live dashboard: https://ngalushi.github.io/access-energy-tracker/

Tracks World Bank and AfDB energy finance, electricity and clean-cooking access, NDCs and Mission 300 in Sub-Saharan Africa since the 2015 Paris Agreement.

## How it updates
- `.github/workflows/update-data.yml` runs every Monday (07:00 Nairobi) and on demand (Actions tab → "Weekly data refresh" → Run workflow).
- `scripts/update.py` pulls the World Bank WDI and Projects APIs, AfDB IATI data (d-portal), Climate Watch NDC data, the AfDB Mission 300 tracker and the World Bank Group Mission 300 Progress Portal, then rewrites `data.json`.
- If a source fails, the last good data is kept and the failure shows in the dashboard's "Data status" panel.
- `index.html` reads `data.json` when it loads.

## Refreshing the AfDB Mission 300 figures by hand

AfDB's Mission 300 tracker refuses automated requests, so two manual routes keep it current:

1. **Weekly check by Claude.** Every Monday morning Claude opens the public tracker in ACCESS's browser (when the Mac is connected), reads the headline figures and updates `manual/afdb_m300.json`.
2. **Anyone at ACCESS.** Open the AfDB Mission 300 Progress Tracker, then on GitHub open `manual/afdb_m300.json`, click the pencil icon, type the new numbers (no commas), set `asof` to today's date (YYYY-MM-DD) and click "Commit changes". The dashboard refreshes within about 3 minutes.

The page uses these figures whenever their date is newer than the last automatic read.
