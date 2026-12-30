"""Independent reconciliation of rule flags to synthetic records; no Tableau runtime."""

import csv, json, unittest, zipfile, xml.etree.ElementTree as ET
from collections import Counter
from hashlib import sha256
from tempfile import TemporaryDirectory
from build_workbook import build, render
from pathlib import Path

P = Path(__file__).resolve().parent


def rows(name):
    with (P / "Data" / name).open(newline="") as f:
        return list(csv.DictReader(f))


def expected(code, r):
    yes = True
    rules = {
        "P01": lambda: (yes, not r["classification"]),
        "P02": lambda: (yes, int(r["rentable_sqft"]) <= 0),
        "P03": lambda: (r["status"] == "Active", not r["certificate_date"]),
        "L01": lambda: (yes, not r["tenant_name"]),
        "L02": lambda: (yes, r["end_date"] < r["start_date"]),
        "L03": lambda: (r["status"] == "Executed", not r["signed_date"]),
        "A01": lambda: (yes, not r["invoice_number"]),
        "A02": lambda: (yes, int(r["amount"]) <= 0),
        "A03": lambda: (r["status"] == "Posted", not r["approval_date"]),
        "C01": lambda: (yes, int(r["budget"]) <= 0),
        "C02": lambda: (int(r["budget"]) > 0, int(r["committed"]) > int(r["budget"])),
        "C03": lambda: (r["status"] == "Closed", not r["completion_date"]),
        "I01": lambda: (yes, not r["policy_number"]),
        "I02": lambda: (r["status"] == "Active", r["expiry_date"] < r["snapshot_date"]),
        "I03": lambda: (yes, int(r["coverage_limit"]) <= 0),
    }
    applicable, failure = rules[code]()
    return int(applicable), int(applicable and failure)


class DIMTests(unittest.TestCase):
    def setUp(self):
        self.results = rows("DIM_Results.csv")

    def test_each_rule_against_sources(self):
        data = {}
        for source in ["property", "leasing", "accounting", "capital", "insurance"]:
            for r in rows(source + "_source.csv"):
                data[(source, r["snapshot_date"], r["record_key"])] = r
        self.assertEqual(len(data), 1800)
        for r in self.results:
            s = data[(r["Rule Source"], r["Snapshot"], r["Record Key"])]
            self.assertEqual(
                expected(r["Rule ID"], s), (int(r["Applicable"]), int(r["Rule Result"])), r
            )

    def test_contract_and_ownership(self):
        catalog = {r["rule_id"]: r for r in rows("rule_catalog.csv")}
        owners = {r["record_key"]: r for r in rows("ownership.csv")}
        keys = {(r["Snapshot"], r["Record Key"], r["Rule ID"]) for r in self.results}
        self.assertEqual(len(keys), 5400)
        self.assertEqual(len(self.results), len(keys))
        for r in self.results:
            for k in ["Owner", "Manager", "Director", "Portfolio"]:
                self.assertEqual(r[k], owners[r["Record Key"]][k.lower()])
            self.assertEqual(r["Rule Name"], catalog[r["Rule ID"]]["rule_name"])

    def test_metrics(self):
        a = json.loads((P / "audit.json").read_text())
        latest = [r for r in self.results if r["Current Snapshot"] == "Yes"]
        exceptions = [r for r in latest if r["Rule Result"] == "1"]
        self.assertEqual(
            (
                len(latest),
                sum(int(r["Applicable"]) for r in latest),
                len(exceptions),
                len({r["Record Key"] for r in exceptions}),
                sum(r["Severity"] == "Critical" for r in exceptions),
            ),
            (900, 830, 102, 95, 13),
        )
        self.assertEqual(
            dict(Counter(r["Snapshot"] for r in self.results if r["Rule Result"] == "1")),
            a["by_snapshot"],
        )

    def test_packaged_workbook(self):
        with zipfile.ZipFile(P / "Synthetic_DIM.twbx") as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(
                z.read("Data/DIM_Results.csv"), (P / "Data/DIM_Results.csv").read_bytes()
            )
            self.assertEqual(z.namelist(), ["Synthetic_DIM.twb", "Data/DIM_Results.csv"])
            xml = z.read("Synthetic_DIM.twb")
            self.assertEqual(xml, (P / "Synthetic_DIM.twb").read_bytes())
            root = ET.fromstring(xml)
            self.assertEqual(len(root.findall("./worksheets/worksheet")), 9)
            self.assertEqual(len(root.findall('.//zone[@type-v2="paramctrl"]')), 4)

    def test_tableau_layout_and_connection(self):
        root = ET.parse(P / "Synthetic_DIM.twb").getroot()
        manifest = {item.tag for item in root.find("document-format-change-manifest")}
        self.assertTrue(
            {
                "SheetIdentifierTracking",
                "WindowsPersistSimpleIdentifiers",
                "IntuitiveSorting",
                "IntuitiveSorting_SP2",
            }
            <= manifest
        )
        attrs = {fmt.get("attr") for fmt in root.iter("format")}
        self.assertFalse({"mark-labels-color", "font-color"} & attrs)
        self.assertEqual(
            [c.get("class") for c in root.iter("connection")], ["federated", "textscan"]
        )
        source = root.find('.//connection[@class="textscan"]')
        self.assertEqual(
            (source.get("directory"), source.get("filename"), source.get("server")),
            ("Data", "DIM_Results.csv", ""),
        )
        for tag in ("extract", "repository-location", "actions"):
            self.assertIsNone(root.find(".//" + tag))
        dash = root.find("dashboards/dashboard")
        self.assertEqual(dash.get("name"), "Data Integrity Monitor")
        active = root.find('windows/window[@maximized="true"]')
        self.assertEqual(active.get("name"), dash.get("name"))
        sheets = {s.get("name") for s in root.findall("worksheets/worksheet")}
        self.assertEqual(sheets, {z.get("name") for z in dash.findall(".//zone[@name]")})
        self.assertEqual(
            sheets,
            {
                w.get("name")
                for w in root.findall("windows/window")
                if w.get("class") == "worksheet" and w.get("hidden") != "true"
            },
        )
        for zoom in (
            'windows/window[@name="Worklist"]/viewpoint/zoom',
            'windows/window/viewpoints/viewpoint[@name="Worklist"]/zoom',
        ):
            self.assertEqual(root.find(zoom).get("type"), "fit-width")
        self.assertTrue(
            all(c.get("value") == '"All"' for c in root.findall(".//column[@param-domain-type]"))
        )

    def test_clean_workbook_build(self):
        with TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "Data").mkdir()
            for path in ("workbook_template.xml", "Data/DIM_Results.csv"):
                (project / path).write_bytes((P / path).read_bytes())
            build(project)
            for name in ("Synthetic_DIM.twb", "Synthetic_DIM.twbx"):
                self.assertEqual((project / name).read_bytes(), (P / name).read_bytes(), name)
            self.assertEqual(
                sha256((project / "Synthetic_DIM.twbx").read_bytes()).hexdigest(),
                "043ea538259398dce316846d61b1bd86b2dd5dd934d73cd7dad3e6a49afe471b",
            )

    def test_parameter_refresh(self):
        data = (P / "Data/DIM_Results.csv").read_bytes()
        template = (P / "workbook_template.xml").read_bytes()
        data = data.replace(b"Invoice number missing", b"New rule & label")
        root = ET.fromstring(render(template, data))
        domains = root.findall('.//column[@name="[Rule focus]"]/members')
        self.assertEqual(len(domains), 2)
        for domain in domains:
            values = [member.get("value") for member in domain]
            self.assertEqual(values[0], '"All"')
            self.assertIn('"New rule & label"', values)
            self.assertNotIn('"Invoice number missing"', values)
        with self.assertRaises(ValueError):
            render(template, data.replace(b"Snapshot,", b"Unknown,", 1))

    def test_invalid_reporting_input(self):
        template = (P / "workbook_template.xml").read_bytes()
        data = (P / "Data/DIM_Results.csv").read_bytes()
        lines = data.splitlines(keepends=True)
        for invalid in [
            data.replace(b"Coastal,No", b"Coastal,No,extra", 1),
            data.replace(b"Coastal,No", b"Coastal", 1),
            data.replace(b"Coastal,No", b"Coastal,Yes", 1),
            data.replace(b"2026-07-31", b"2027-01-31", 1),
            data.replace(b"1,accounting,1", b"1,accounting,0", 1),
            data + lines[1],
            b"".join(lines[:-1]),
        ]:
            with self.assertRaises(ValueError):
                render(template, invalid)

    def test_filter_totals_and_worklist(self):
        cases = [
            ({}, (102, 95, 13, 15)),
            ({"Director": "Finance Director"}, (40, 35, 9, 6)),
            ({"Business Function": "Leasing"}, (18, 17, 4, 3)),
            ({"Portfolio": "Coastal"}, (39, 36, 3, 12)),
            ({"Rule Name": "Invoice number missing"}, (10, 10, 0, 1)),
            (
                {
                    "Director": "Finance Director",
                    "Business Function": "Accounting",
                    "Portfolio": "Coastal",
                },
                (13, 11, 2, 3),
            ),
            ({"Director": "Finance Director", "Business Function": "Leasing"}, (0, 0, 0, 0)),
        ]
        flags = [r for r in self.results if r["Rule Result"] == "1"]
        trend = Counter(r["Snapshot"] for r in flags)
        self.assertEqual([trend[m] for m in sorted(trend)], [260, 234, 215, 179, 137, 102])
        for scope, expected_counts in cases:
            work = [
                r
                for r in flags
                if r["Current Snapshot"] == "Yes" and all(r[k] == v for k, v in scope.items())
            ]
            with self.subTest(scope=scope):
                self.assertEqual(len(work), len({(r["Record Key"], r["Rule ID"]) for r in work}))
                self.assertEqual(
                    (
                        len(work),
                        len({r["Record Key"] for r in work}),
                        sum(r["Severity"] == "Critical" for r in work),
                        len({r["Rule ID"] for r in work}),
                    ),
                    expected_counts,
                )


if __name__ == "__main__":
    unittest.main()
