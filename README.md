# Waystar Claim Checker

Windows application for checking Medicare claims in Waystar from a receivables
workbook. This repository contains the live Waystar application and the local
Kantime Engine it uses. No patient workbooks, reports, browser profiles, credentials
or saved run databases are included.

## Setup

Use Windows, Python 3.12 and Microsoft Edge. From the repository root:

```powershell
py -3.12 -m venv waystar-claim-checker\.venv
waystar-claim-checker\.venv\Scripts\python.exe -m pip install -e .\Kantime-engine-main
waystar-claim-checker\.venv\Scripts\python.exe -m pip install -e ".\waystar-claim-checker[build]"
Copy-Item waystar-claim-checker\portal-profile.example.json waystar-claim-checker\portal-profile.json
waystar-claim-checker\.venv\Scripts\python.exe waystar-claim-checker\main.py
```

Sign in to Waystar and complete MFA in the application browser. Select the input
workbook, then start automation. The default batch size is 10 invoices. Browser options are under Settings (gear icon); both the separate automation window and personal Edge connection are supported. Open Browser starts at https://login.zirmed.com/ui.
Use **Open Output File** to open the latest successfully saved report. The file button becomes available
after a report is saved and follows any `Updated` copy created when Excel has
the previous report open.

Collection Transformer v4 reports from HHAeXchange, AlayaCare and KanTime are
supported, including CSV inputs. Invoice aliases include `Invoice #`,
`InvoiceNumber`, `Invoice Number` and `Invoice No`.

The exported workbook contains only Claims and Summary and opens on Claims.
Source worksheets, unrelated sheets and the internal Results sheet are excluded.
Portal results use the exact headers `Claim ID / TRN`, `Billed Amount`,
`Paid amount`, `Claim status`, `Denial Reason`, `Finalized Date`,
`Payment/Check Number` and `Payment/Check Date`. Existing tracking values from
`Last Action Taken`/`LAT` and `Recheck` are carried into Claims.

Rows with Recheck set to `No`, `N`, `False` or `0` bypass portal searches and retain
their prior portal results. Recheck has an active YES/NO dropdown. Portal columns
use the standard blue headers, Calibri 11, thin grey borders, 26pt header and 20pt
data rows, visible gridlines, and content-aware column widths and row heights.
Long descriptions wrap in columns up to 72 characters wide. Multiple claims are numbered
within the portal cells on a single invoice row.

Claims contains the exported invoice and claim rows; Summary contains run totals.
Select the Claims sheet to import Excel progress into a
fresh local database. The original file is unchanged; output is saved atomically
to a separate report. Workbook preservation uses openpyxl's normal workbook mode,
so export memory grows with workbook size.

## Repository structure

- `waystar-claim-checker/src`: live portal adapter, field mapping and desktop entry point.
- `waystar-claim-checker/tests`: parser, export, retry and local Edge tests.
- `Kantime-engine-main/src`: browser lifecycle, durable encrypted state and report generation.
- `Kantime-engine-main/tests`: engine regression tests.

See [application instructions](waystar-claim-checker/README.md) and
[engine documentation](Kantime-engine-main/README.md) for details.

## Tests

```powershell
waystar-claim-checker\.venv\Scripts\python.exe -m unittest discover -s waystar-claim-checker\tests -v
Push-Location Kantime-engine-main
..\waystar-claim-checker\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
Pop-Location
```

The browser test intercepts a local test page in headless Edge; it does not access
real claims. Authenticated portal behavior requires testing with your own account.

## Automatic portal and reason detection

The desktop interface no longer requires Agency or Payer / Automation selection.
Open the Claims portal to check in Waystar before starting. The application
recognizes the supported ClaimsEditor and Analytics integrations and reuses a
ready Claims page. If multiple NGS/Medicare worksheets match, it asks which
worksheet to process. Office and Payor values are resolved from input rows and explicit portal identity
labels. Conflicts are flagged for review before searching; no payer is inferred
from the portal hostname or office name.

Primary Reason detection is automatic for NGS, Palmetto GBA and HH Medicare.
Each cell is checked separately: explicit reason popup links are clicked; other
cells use a descriptive title or a fresh hover tooltip. If no tooltip appears,
a generic clickable code is opened and its popup description is verified against
the code. Popups close before continuing. Missing, ambiguous or mismatched
reasons fail the invoice for retry instead of exporting an unverified description.
No agency or payer selection is required, and mixed click/hover rows are supported.

The interface shows the current claim and an animated loading indicator during
preparation, automation, export and stopping. Detailed events remain in the
execution log file. The UI smoke check verifies the hidden selectors, current
claim display and loading animation:

```powershell
waystar-claim-checker\.venv\Scripts\python.exe waystar-claim-checker\main.py --ui-smoke-test
```

## Build the Windows executable

Use a standard Windows Python installation with Tcl/Tk. Local copied Tcl/Tk files
in `.kantime-build` are used when present; otherwise the build uses Python's Tcl/Tk.

```powershell
Push-Location waystar-claim-checker
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean "Waystar Claim Checker.spec"
Copy-Item portal-profile.json dist\portal-profile.json
Pop-Location
```

Keep `portal-profile.json` beside the executable. The example profile contains
selectors only, without login information. Verify selectors against the portal
layout used by your account before processing production workbooks.

## Waystar master-standard interpretation

The original input file keeps its headers, positions, tracking history, formulas
and unrelated worksheets. Only Claims and Summary are included in the output.

The ten standard output/tracking columns use the reference's per-column minimum
widths and multiline alignment in Claims. Description columns expand up to 72
characters and row heights grow to fit wrapped text. Recheck validation
is present in Claims. Summary gridlines are visible.

For Waystar, keep the actual verified Primary Reason description even for fully
paid claims (explicit user-approved exception). A known zero paid amount without
a check number uses --; unknown payment/check values remain blank, and no dates
or zero-dollar payments are invented. Missing input markers such as null, NaN and
NaT are treated as missing. Duplicate-header fallbacks consistently use the first
occurrence without deleting duplicate source columns.

See [Waystar output standard](docs/Waystar-Output-Standard.md) for the scoped contract and approved interpretations.

Office and Payor detection supports NGS, Palmetto GBA and HH Medicare. Output
metadata includes Identity Review; conflicting file/portal identity is not guessed.
The Claims review sheet now labels the payer column Payor and can still import
older Contract headers. Blank identity remains reviewable rather than defaulting
to NGS. The optional verified portal-profile payor_selector can target a payer
label when the portal does not expose a standard Payer:/Payor:/Contract: label.
