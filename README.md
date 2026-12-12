# Record Date Forensics

**An interactive corporate-actions control casebook: when a late position correction arrives, reconstruct what was known at allocation and decide which book-level adjustments deserve approval.**

[Open the workbench](https://rpate2000.github.io/record-date-forensics/) · Or open `index.html` locally, without a server or network connection.


## Technical skills demonstrated

| Skill | Working evidence |
| --- | --- |
| Bitemporal corporate-action controls | [SQLite audit view](audit.sql) and knowledge cutoffs |
| Reproducible Python and SQL parity | [Generator and allocator](build.py), [test suite](test_audit.py) |
| Case investigation and dashboard UX | [Interactive evidence docket](index.html) and CSV export |

## Live checkpoint comparison

Keep the initial 08:00 allocation fixed and move the review checkpoint from 08:00 to 18:00. The liability, gross/net correction, deferred count, witness list, and downloadable evidence update together. For CA-101/B00001, move from noon to 16:00 to see the delayed 95-share version become eligible while the future-effective version stays excluded.

## The finding

In synthetic event **CA-101**, noon review identifies **171 affected books**. Increases total **$2,282.06**, reductions total **$1,818.08**, and the signed net is only **+$463.98**. Using the signed net as the investigation threshold would conceal **$4,100.14** in book-level change. Review and approve directional adjustments separately, then reconcile the total to custody evidence.

Open **B00001** in that case. The initial position was 100 shares. A valid amendment known at 11:10 raised it to 125. A 900-share record known at 11:30 is effective on the next day and must not be selected, while a 95-share record known at 16:00 must wait for the next review. The entitlement moves from **$22.00 to $27.50**. For the stock example, choose **CA-103**: for the same position change, a 3-for-4 distribution moves from 75 to 93 whole shares, with a remaining 3/4 share, separately reported.

## What this demonstrates

- **Corporate-actions operations:** record-date eligibility, cash and stock distributions, restatements and independent approval.
- **Temporal data modeling and SQL:** separate effective date from knowledge time; filter before ranking; independently reconcile SQLite window-function output to the Python build across all events.
- **Exception analysis and BI design:** compare original and revised liability, explain directional movements, inspect position-version provenance, and download a machine-readable witness exhibit.
- **Testing and handoff:** documented ranking and amount rules; fixture-based controls; source fingerprint and reproducible browser artifacts.

## Dataset and measurement

The seeded model produces **315,484 synthetic position-version rows** across **36 independent events** with **8,000 books per event**. It includes amendment clusters by event, snapshots crossing inclusive knowledge cutoffs, tied arrival times with sequence precedence, re-amendments, future-effective records, and event-specific money/share rates. Fully fictitious; not employer, market-infrastructure, or customer data.

Effective day is relative to record date. Knowledge minute 0 marks record-day close at simulated midnight; 480/720 are 08:00 and 12:00 next day. Choose the latest eligible effective day, then maximum knowledge minute and version sequence. Amount computations use integer cents for cash or per-book integer whole shares and distinct remainders for stock. “Affected” counts a changed entitlement, not every changed position or remainder. Gross = increases + magnitude of reductions. Stock and cash are never summed together. Deferred and future-effective exception counts may overlap.

No tax, claims, trade-date entitlement rules, settlement calendars, cash-in-lieu, or payments execution. The allocation is a simulated liability snapshot, not a record of postings. Do not treat the model as vendor specification or market procedure.

## Reproduce

Python 3.10+ and its bundled SQLite (window-function support), no third-party packages:

```sh
python3 build.py --db /tmp/record-date-forensics.sqlite
python3 -m unittest -v test_audit.py
```

The first command regenerates the compact browser exhibit and the complete optional SQLite data, and cross-checks every event and checkpoint using `audit.sql`. Without `--db`, the build regenerates only `evidence.js`. The dashboard ships aggregate evidence plus one fixed witness and up to seven high-impact witness books per event; use the generated SQLite database to audit the complete version history.
