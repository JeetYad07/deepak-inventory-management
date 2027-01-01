# Daily report and Excel

**Status:** approved on 1 January 2027.

## Why

Deepak wants to see, for each day, how much material each worker was given, and at the end of the day how much each worker made, by pieces and by type. Both are already recorded, but no screen shows them together. He also wants Excel import and export, and a site that is always on for 4-5 users.

## Goals

- **Daily report (Roz ka hisaab):** a page with a date picker and one card per worker, showing:
  - material given that day, by product, size and material
  - work done that day, by product, size and type of work
  - material returned, used and scrapped that day
  - material still with the worker now, labelled as now and not as of the chosen day
- **Export to Excel:** a day or a date range, with sheets for material given, work done and a worker summary.
- **Import from Excel, owner only:** workers, materials, and products with sizes. Download a template, upload it, see every mistake by row, then confirm.
- **Always on:** hosting steps for the paid plans.

**Not goals:** importing daily entries, stock, rates or payments; changing or deleting existing records by import; PDF; a new host.

**Must never happen:**
- Pieces from different types of work added into one total: the same piece would count twice.
- Rupees shown or exported to someone who may not see wages. The server decides this.
- Half an import saved. It is all or nothing, and checked again on confirm.
- Names typed in the app running as formulas when an export is opened.

## Approaches

| | For | Against |
|---|---|---|
| **A. Report and Excel files made by the server (picked)** | One set of figures and permission checks for both page and file; import uses the same rules as the setup screens | One new Python package |
| B. Excel made in the browser | No server package | Larger app on phones; import rules written twice |
| C. Google Sheets sync | Familiar to edit | Wages held in a second place, more accounts, edits bypass the checks |

## Rules

- A worker appears if they were given material, returned or used any, or worked that day.
- Different units are never added together.
- Everyone signed in sees quantities. Amounts go only to the owner and supervisors allowed to pay.
- Quantities in Excel are numbers and dates are dates, so they can be summed and sorted.
- Import adds new records only. Rows that already exist are reported and skipped, never overwritten.
- No database change is expected.

## Hosting

Stay on Render and Neon. Render's $7/month instance does not sleep. Neon's pay-as-you-go plan is estimated at about $8/month for 10 active hours a day at 0.25 CU, with up to 7 days of history. Prices read on 1 January 2027. The account owner makes these upgrades; `render.yaml` changes only when they agree to the charge.

## Left to the builder

The Excel package, file size and row limits, the longest export range, wording in both languages, and where the page sits in the menu.
