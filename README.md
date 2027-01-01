# Data Integrity Monitor

**Enterprise data quality and governance | Gabriel Baird**

**[Open the interactive Data Integrity Monitor](https://gabrielbaird.com/visualizations/data-integrity-monitor/)** to explore the fictional worklist in your browser.

The December worklist contains **102 exceptions across 95 records**. Why the difference? Invoice record `PROP-018/ACC-018` has a missing invoice number and a nonpositive amount. Its steward sees two issues to resolve on one record.

[Download the packaged Tableau workbook](Synthetic_DIM.twbx) or [review the results](audit.json). All examples, rules and ownership assignments are fictional. The dashboard helps route work to a source owner. Corrections happen in the source system.

![Independent synthetic dashboard design preview (not a Tableau screenshot)](Synthetic_DIM_Preview.png)

## Open and explore
1. Use the interactive dashboard above or open `Synthetic_DIM.twbx` in Tableau Desktop or Tableau Public authoring.
2. On the dashboard, change **View as** from All to a fictional steward, manager, or director. This is a simulated role scope, not row-level security.
3. Select a business function, portfolio, or rule focus. All four parameters apply to all views.
4. Review the monthly trend, rule counts, function and owner rollups, and the exception worklist. The worklist shows observed and expected values; remediation occurs in a source system, not in the dashboard.
5. For a quick check, select Finance Director, Accounting and Coastal with Rule focus set to All. Expect 13 exceptions on 11 distinct records. Two exceptions are critical and three rules are flagged. Reset the controls to All to see 102 worklist rows.

The packaged workbook passed local validation in Tableau Desktop 2026.3.3 for macOS. All nine worksheets, the default view and six filter selections matched the synthetic data. The dashboard is 1200 × 800. Use presentation mode or scroll in shorter windows. The preview above is an independent illustration. The workbook includes an owner chart and a scrollable worklist.

## Data architecture

```
Five source tables + ownership map
        ↓
Five wide SQL validation views (rule flags, applicability, observed values)
        ↓
One normalized rule-results view (UNION ALL equivalent of unpivot)
        ↓
Reporting view enriched with ownership, manager, director, portfolio
        ↓
Month-end snapshot results CSV → reusable Tableau dashboard
```

The grain is snapshot date × evaluated record key × rule ID. This demonstration uses a generic optional related-record ID, rather than a lease-only field, to accommodate invoices, projects and policies as well as leases. The five core fields are Entity ID, Related Record ID, Rule Name, Rule Result and Rule Source. Rule ID is a stable identifier; Record Key identifies the evaluated entity or entity/related-record pair, avoiding ambiguous counts across sources.

- **1** = the implemented rule detected an exception.
- **0** = rule did not detect an exception; it may not have been applicable. The separate Applicable field distinguishes non-applicability.
- **Open exceptions** = sum of binary rule results at a particular snapshot.
- **Distinct affected records** = distinct count of Record Key with one or more exceptions at that snapshot. This is not additive across rules.
- **Critical exceptions** = sum of flags for rules classified Critical.
- **Rules with exceptions** = distinct count of rule IDs that fired.
- **Historical trend** = sum of flags separately at each comparable snapshot; it does not measure remediation duration, causality, or overall data accuracy.
- **View as** is a demonstration parameter, not a security mechanism. Tableau Public workbooks and underlying synthetic data may be downloaded by the public.

## Representative scale (all fictional)
300 evaluated records across 5 business functions and 15 validation rules; 6 monthly snapshots (July–December 2026); 5,400 evaluations. Latest sampled date: December 31, 2026 (fictional, not a production reporting date).

Latest snapshot: 900 evaluations, 830 applicable, 102 exceptions, 95 distinct affected records, 13 critical exceptions. Rule coverage and record population are stable; seeded synthetic defects decline over time with some new defects. These figures are illustrative and must never be presented as employer performance.

## Files
- `Synthetic_DIM.twbx`: packaged Tableau dashboard with its reporting CSV.
- `Synthetic_DIM.twb`: unpackaged Tableau workbook XML, editable alongside the Data directory.
- `Data/DIM_Results.csv`: normalized evaluated rule results (includes flagged and unflagged rows).
- `Data/*_source.csv`: fictional raw records at each snapshot.
- `Data/ownership.csv`: fictional assignment and hierarchy map.
- `Data/rule_catalog.csv`: documented rule metadata, condition, observed and expected value.
- `validation_rules.sql`: SQLite table definitions and source-specific wide views, generated normalized rule output, reporting enrichment.
- `generate_data.py`: deterministic data and SQL generation, executes the rules in SQLite and validates the output. Python standard library only. Run `python3 generate_data.py`.
- `workbook_template.xml` holds the Tableau layout, connection schema, calculations and stable sheet IDs. Edit this file to make lasting layout changes.
- `build_workbook.py` populates both copies of the four control lists from the reporting CSV, writes the standalone XML and packages it with the same CSV.
- `audit.json`: computed reconciliation of generated results.
- `Synthetic_DIM_Preview.png`: independently rendered design preview using computed data, not a Tableau screenshot.

For an independent SQL rebuild, create the six tables using the CREATE TABLE statements in validation_rules.sql, import source files and ownership CSV with blank nullable values converted to NULL (secondary_id remains empty for property records), and execute the subsequent CREATE VIEW statements. Alternatively run generate_data.py, which creates the data, runs the SQL, and exports everything in one step. A new rule can be added to a source-specific rule catalog and emitted using the standardized contract; the dashboard rule-name dimension does not require a new chart. The Rule focus parameter is a static demo list and should be refreshed for new rule labels (build_workbook.py regenerates it).

## Independent verification and production boundaries

Run the following commands in the project directory with Python 3.9 or later. The generator and builder use only the standard library. The first command replaces the demo data, SQL and audit. The second replaces both workbook files. Keep any custom edits separately.

```sh
python3 generate_data.py
python3 build_workbook.py
python3 -m unittest discover -v
```

The nine tests check source rules, ownership, snapshot totals, unique results, workbook contents, control refresh and a clean rebuild. The reference build used CPython 3.13.3 on macOS. The exact-byte test compares the packaged file to the natively tested SHA-256. A different compression library can change ZIP bytes. Recheck the XML and CSV and repeat native validation before treating a changed package as verified. The builder checks row width, rule flags, unique record and rule pairs, and matching populations across the six month-ends. To move to another period, update the template's date labels and the generator together.

Only the optional design illustration requires Matplotlib. To regenerate it in an isolated environment on macOS or Linux, use Python 3.11 or later.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install matplotlib==3.10.8
.venv/bin/python preview.py
```

A production service needs source-owner-approved definitions, explicit null handling per field, effective-dated owner assignments, rule versioning, exception SLAs, remediation logging, alert routing, access control and monitoring of rule coverage. The demo does not establish false-negative rates, enforce user entitlements, or implement a workflow for fixing source records. Use a separate compliance review before publishing any real data.

## License

Original source code is MIT licensed; see [LICENSE](LICENSE) and [license scope](LICENSE_SCOPE.md).
