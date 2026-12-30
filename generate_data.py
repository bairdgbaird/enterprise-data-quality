"""Rebuild synthetic DIM records, rule views, long-format output and audit. Python stdlib only."""

import sqlite3, random, csv, json, pathlib, calendar
from collections import Counter

P = pathlib.Path(__file__).resolve().parent
D = P / "Data"
D.mkdir(exist_ok=True)
rng = random.Random(72619)
months = [f"2026-{m:02}-{calendar.monthrange(2026,m)[1]}" for m in range(7, 13)]
portfolios = ["North", "Central", "Coastal"]
# Each source: field names, clean generator, rule definitions (code, label, severity, applicability, predicate, observed, expected).
specs = {
    "Property": (
        "property",
        ["classification", "rentable_sqft", "status", "certificate_date"],
        [
            (
                "P01",
                "Property classification missing",
                "Medium",
                "1",
                "classification IS NULL OR classification = ''",
                "COALESCE(classification,'(blank)')",
                "Assigned classification",
            ),
            (
                "P02",
                "Rentable area nonpositive",
                "High",
                "1",
                "rentable_sqft <= 0",
                "CAST(rentable_sqft AS TEXT)",
                "Greater than zero",
            ),
            (
                "P03",
                "Active property certificate missing",
                "High",
                "status = 'Active'",
                "certificate_date IS NULL",
                "COALESCE(certificate_date,'(blank)')",
                "Certificate date for active property",
            ),
        ],
    ),
    "Leasing": (
        "leasing",
        ["tenant_name", "start_date", "end_date", "status", "signed_date"],
        [
            (
                "L01",
                "Tenant name missing",
                "Medium",
                "1",
                "tenant_name IS NULL OR tenant_name = ''",
                "COALESCE(tenant_name,'(blank)')",
                "Nonblank tenant name",
            ),
            (
                "L02",
                "Lease dates reversed",
                "High",
                "1",
                "end_date < start_date",
                "start_date || ' / ' || end_date",
                "End date on or after start",
            ),
            (
                "L03",
                "Executed lease unsigned",
                "Critical",
                "status = 'Executed'",
                "signed_date IS NULL",
                "COALESCE(signed_date,'(blank)')",
                "Signature date for executed lease",
            ),
        ],
    ),
    "Accounting": (
        "accounting",
        ["invoice_number", "amount", "status", "approval_date"],
        [
            (
                "A01",
                "Invoice number missing",
                "Medium",
                "1",
                "invoice_number IS NULL",
                "COALESCE(invoice_number,'(blank)')",
                "Invoice number assigned",
            ),
            (
                "A02",
                "Invoice amount nonpositive",
                "High",
                "1",
                "amount <= 0",
                "CAST(amount AS TEXT)",
                "Amount greater than zero",
            ),
            (
                "A03",
                "Posted invoice unapproved",
                "Critical",
                "status = 'Posted'",
                "approval_date IS NULL",
                "COALESCE(approval_date,'(blank)')",
                "Approval date for posted invoice",
            ),
        ],
    ),
    "Capital Projects": (
        "capital",
        ["budget", "committed", "status", "completion_date"],
        [
            (
                "C01",
                "Project budget nonpositive",
                "High",
                "1",
                "budget <= 0",
                "CAST(budget AS TEXT)",
                "Approved budget greater than zero",
            ),
            (
                "C02",
                "Commitments exceed budget",
                "High",
                "budget > 0",
                "committed > budget",
                "CAST(committed AS TEXT) || ' / ' || CAST(budget AS TEXT)",
                "Commitments no greater than budget",
            ),
            (
                "C03",
                "Closed project completion missing",
                "Medium",
                "status = 'Closed'",
                "completion_date IS NULL",
                "COALESCE(completion_date,'(blank)')",
                "Completion date for closed project",
            ),
        ],
    ),
    "Insurance": (
        "insurance",
        ["policy_number", "expiry_date", "status", "coverage_limit"],
        [
            (
                "I01",
                "Policy number missing",
                "Medium",
                "1",
                "policy_number IS NULL",
                "COALESCE(policy_number,'(blank)')",
                "Policy number assigned",
            ),
            (
                "I02",
                "Active policy expired",
                "Critical",
                "status = 'Active'",
                "expiry_date < snapshot_date",
                "expiry_date",
                "Expiry on or after snapshot date",
            ),
            (
                "I03",
                "Coverage limit nonpositive",
                "High",
                "1",
                "coverage_limit <= 0",
                "CAST(coverage_limit AS TEXT)",
                "Positive coverage limit",
            ),
        ],
    ),
}
owners = {f: [f"{f.split()[0]} Steward {i}" for i in range(1, 4)] for f in specs}
con = sqlite3.connect(":memory:")
con.execute(
    "CREATE TABLE ownership (record_key TEXT PRIMARY KEY, owner TEXT, manager TEXT, director TEXT, portfolio TEXT)"
)
basecols = ["snapshot_date", "entity_id", "secondary_id", "record_key"]
sql = []
# Create deterministic stable records; persistent defect cohorts shrink, with some new exceptions.
for fi, (func, (source, fields, rules)) in enumerate(specs.items()):
    cols = basecols + fields
    types = [
        (
            "INTEGER"
            if f in ("rentable_sqft", "amount", "budget", "committed", "coverage_limit")
            else "TEXT"
        )
        for f in cols
    ]
    ddl = f"CREATE TABLE {source} (" + ", ".join(f"{f} {t}" for f, t in zip(cols, types)) + ");"
    sql.append(ddl)
    con.execute(ddl)
    for i in range(1, 61):
        entity = f"PROP-{(i-1)%60+1:03d}"
        secondary = "" if source == "property" else f"{source[:3].upper()}-{i:03d}"
        key = entity if not secondary else entity + "/" + secondary
        owner = owners[func][(i - 1) % 3]
        mgr = f"{func} Manager"
        director = "Operations Director" if fi in (0, 1, 3) else "Finance Director"
        con.execute(
            "INSERT INTO ownership VALUES (?,?,?,?,?)",
            (key, owner, mgr, director, portfolios[(i // 3 + fi) % 3]),
        )
        # A fixed latent value creates comparable, gradually improving snapshots.
        latent = [rng.random() for _ in rules]
        active = i % 5 != 0
        for mi, date in enumerate(months):
            # Rates decrease, with occasional new defects injected independently.
            bad = [
                x < max(0.035, (0.31 - 0.035 * j) - 0.033 * mi) or rng.random() < 0.018
                for j, x in enumerate(latent)
            ]
            a, b, c = bad
            if source == "property":
                values = [
                    None if a else ["Industrial", "Office", "Retail"][i % 3],
                    0 if b else 20000 + i * 700,
                    "Active" if active else "Inactive",
                    None if c else "2026-01-15",
                ]
            elif source == "leasing":
                values = [
                    None if a else f"Fictional Tenant {i:03d}",
                    "2026-03-01",
                    "2025-12-31" if b else "2028-03-01",
                    "Executed" if active else "Draft",
                    None if c else "2026-02-01",
                ]
            elif source == "accounting":
                values = [
                    None if a else f"INV-{i:03d}",
                    -100 if b else 1250 + i * 70,
                    "Posted" if active else "Draft",
                    None if c else "2026-06-15",
                ]
            elif source == "capital":
                values = [
                    0 if a else 100000,
                    130000 if b else 65000,
                    "Closed" if active else "Open",
                    None if c else "2026-06-21",
                ]
            else:
                values = [
                    None if a else f"POL-{i:03d}",
                    "2026-06-30" if b else "2027-06-30",
                    "Active" if active else "Inactive",
                    0 if c else 1000000,
                ]
            con.execute(
                f"INSERT INTO {source} VALUES (" + ",".join("?" for _ in cols) + ")",
                [date, entity, secondary, key] + values,
            )
    # Export raw source, SQL view wide rule flags + observed values, explicit applicability.
    with (D / f"{source}_source.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(con.execute(f"SELECT * FROM {source}"))
    expressions = []
    for code, label, sev, app, pred, obs, exp in rules:
        expressions.extend(
            [
                f"CASE WHEN ({app}) AND ({pred}) THEN 1 ELSE 0 END AS {code}",
                f"CASE WHEN ({app}) THEN 1 ELSE 0 END AS {code}_app",
                f"{obs} AS {code}_observed",
            ]
        )
    q = (
        f"CREATE VIEW {source}_checks AS SELECT "
        + ", ".join(basecols + expressions)
        + f" FROM {source};"
    )
    sql.append(q)
    con.execute(q)
sql.insert(
    0,
    "CREATE TABLE ownership (record_key TEXT PRIMARY KEY, owner TEXT, manager TEXT, director TEXT, portfolio TEXT);",
)
with (D / "ownership.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["record_key", "owner", "manager", "director", "portfolio"])
    w.writerows(con.execute("SELECT * FROM ownership"))


# Generate one branch per rule from rule metadata, resembling an UNPIVOT; no custom dashboard chart per rule.
def lit(s):
    return "'" + s.replace("'", "''") + "'"


branches = []
catalog = []
for func, (source, fields, rules) in specs.items():
    for code, label, sev, app, pred, obs, exp in rules:
        branches.append(
            f"SELECT snapshot_date, entity_id, secondary_id, record_key, {lit(code)} AS rule_id, {lit(label)} AS rule_name, {code} AS rule_result, {lit(source)} AS rule_source, {code}_app AS applicable, {lit(func)} AS business_function, {lit(sev)} AS severity, {code}_observed AS observed_value, {lit(exp)} AS expected_value FROM {source}_checks"
        )
        catalog.append([code, label, source, func, sev, app, pred, obs, exp])
q = "CREATE VIEW rule_results AS\n" + "\nUNION ALL\n".join(branches) + ";"
sql.append(q)
con.execute(q)
q = """CREATE VIEW dim_reporting AS SELECT r.*, o.owner, o.manager, o.director, o.portfolio FROM rule_results r JOIN ownership o ON r.record_key=o.record_key;"""
sql.append(q)
con.execute(q)
(P / "validation_rules.sql").write_text(
    "-- Portable SQLite example. Import the six source CSVs into matching tables, then run the views.\n"
    + "\n\n".join(sql)
    + "\n"
)
with (D / "rule_catalog.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "rule_id",
            "rule_name",
            "rule_source",
            "business_function",
            "severity",
            "applicability_sql",
            "exception_sql",
            "observed_sql",
            "expected_value",
        ]
    )
    w.writerows(catalog)
# Dashboard-friendly columns (five core contract fields plus context).
headers = [
    "Snapshot",
    "Entity ID",
    "Related Record ID",
    "Record Key",
    "Rule ID",
    "Rule Name",
    "Rule Result",
    "Rule Source",
    "Applicable",
    "Business Function",
    "Severity",
    "Observed Value",
    "Expected Value",
    "Owner",
    "Manager",
    "Director",
    "Portfolio",
    "Current Snapshot",
]
rows = [
    list(r) + ["Yes" if r[0] == months[-1] else "No"]
    for r in con.execute("SELECT * FROM dim_reporting ORDER BY snapshot_date,rule_id,record_key")
]
con.close()
with (D / "DIM_Results.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(headers)
    w.writerows(rows)
assert len(rows) == 6 * 300 * 3 and len({(r[0], r[3], r[4]) for r in rows}) == len(rows)
assert all(r[6] in (0, 1) and (r[8] or not r[6]) for r in rows)
latest = [r for r in rows if r[-1] == "Yes"]
exceptions = [r for r in latest if r[6]]
assert len({r[3] for r in latest}) == 300 and len({r[4] for r in latest}) == 15
audit = {
    "snapshots": months,
    "evaluations": len(rows),
    "latest_evaluations": len(latest),
    "latest_applicable": sum(r[8] for r in latest),
    "latest_exceptions": len(exceptions),
    "latest_affected_records": len({r[3] for r in exceptions}),
    "critical_exceptions": sum(r[10] == "Critical" for r in exceptions),
    "by_rule": dict(Counter(r[5] for r in exceptions)),
    "by_function": dict(Counter(r[9] for r in exceptions)),
    "by_snapshot": {m: sum(r[6] for r in rows if r[0] == m) for m in months},
}
(P / "audit.json").write_text(json.dumps(audit, indent=2))
print(json.dumps(audit, indent=2))
