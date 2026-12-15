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

## Checking the banks' own figures (MDB checks)

The "Checking the banks' own figures" section tests published MDB numbers instead of accepting them. Each weekly run rebuilds `checks` in `data.json`:

- **Do the headlines add up?** World Bank Group Mission 300 headline vs the sum of its project results and of its fiscal-year bars; AfDB headline vs on-grid + off-grid + mini-grid; AfDB people per household connection vs a plausible household size.
- **Do the banks agree with the OECD?** Energy commitments in the banks' own data (World Bank Projects API, AfDB IATI) vs the OECD Creditor Reporting System (sector 230, ODA + OOF, Sub-Saharan Africa), over the years both cover. Gaps over 10% are flagged.
- **Is the money being spent?** OECD disbursements ÷ commitments for each bank.
- **Do project amounts match the documents?** AfDB amounts in IATI vs the amount in the project's own page or appraisal report (from the verification register).
- **Manual checks.** Comparisons against utility or regulator reports, Tracking SDG7, completion reports (ICR/PCR) and evaluation ratings (IEG/IDEV) go in `manual/independent_checks.csv`, one row per claim: the bank's figure and source, the independent figure and source, a link, unit, who checked it and when. Leave `status` blank to let the 10% rule decide, or write `match`, `discrepancy` or `unverified`.
