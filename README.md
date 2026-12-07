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

## Weekly accuracy check (verification register)

Every figure on the dashboard carries a status: **Confirmed**, **Checked** or **Unverified**.

- `verification/queue.csv` is rewritten by the weekly refresh. It lists every World Bank and AfDB energy project in Sub-Saharan Africa since 2015, with its amount, automatic category split and status. Unverified projects come first, largest first, and new projects are dated in `first_seen`.
- `verification/register.csv` holds the checked values. One row per project: bank, project id, category shares (must add to 100), access share, clean cooking amount if stated, the link to the document used, who checked it and when. Values in the register replace the automatic screen on the dashboard.
- **Weekly cycle:** after the Monday refresh, Claude reads the project documents (appraisal report, financing agreement or results report) for all new projects plus the next largest unverified ones, adds rows to the register with links, and posts the list in the project thread.
- **Second check:** an ACCESS reviewer opens each new row, follows the link, and if it is right fills in `second_check_by` and `second_check_on` on GitHub. The project then shows as Confirmed.
- **What counts as access:** a project counts as energy access only if it meets at least one of seven criteria adapted from the CAFOD/ODI methodology (new connections for low-income households, services for the poor such as clinics and schools, reliability in poor areas, targeted affordability, productive uses, peri-urban grid extension, rural and off-grid). See [`verification/ACCESS_CRITERIA.md`](verification/ACCESS_CRITERIA.md). The criteria met are recorded in the register's `access_criteria` column, e.g. `A1;A7`.
- If a bank changes a project's amount after it was checked, the queue flags it in `amount_changed_since_check` and it is re-checked the next week.
