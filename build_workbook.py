"""Build both Tableau files from the local layout template and reporting CSV."""

import csv
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile

PROJECT = Path(__file__).resolve().parent
CSV_PATH = "Data/DIM_Results.csv"
TWB = "Synthetic_DIM.twb"
TWBX = "Synthetic_DIM.twbx"
# Use the same metadata for every build, regardless of input file mtimes.
ZIP_TIME = (2026, 12, 29, 12, 0, 0)
CONTROLS = {
    "[View as]": ("Director", "Manager", "Owner"),
    "[Business function]": ("Business Function",),
    "[Portfolio scope]": ("Portfolio",),
    "[Rule focus]": ("Rule Name",),
}


def render(template, data):
    root = ET.fromstring(template)
    # ElementTree drops the unused Tableau namespace on parsing.
    root.set("xmlns:user", "http://www.tableausoftware.com/xml/user")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""), strict=True)
    schema = root.findall("datasources/datasource/connection/relation/columns/column")
    if reader.fieldnames != [column.get("name") for column in schema]:
        raise ValueError("CSV header differs from the Tableau text connection schema")
    fields = {field: set() for group in CONTROLS.values() for field in group}
    # The visible month labels and report date are part of the verified template.
    months = {
        a.get("key").strip('"') for a in root.findall(".//column[@name='[Snapshot]']/aliases/alias")
    }
    if not months:
        raise ValueError("Missing snapshot aliases")
    current = max(months)
    seen = {month: set() for month in months}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Unexpected field count on CSV line {reader.line_num}")
        snapshot = row["Snapshot"]
        if snapshot not in months or row["Current Snapshot"] != (
            "Yes" if snapshot == current else "No"
        ):
            raise ValueError(f"Snapshot differs from the template on CSV line {reader.line_num}")
        if (row["Applicable"], row["Rule Result"]) not in {("1", "0"), ("1", "1"), ("0", "0")}:
            raise ValueError(f"Invalid rule flags on CSV line {reader.line_num}")
        key = (row["Record Key"], row["Rule ID"])
        if not all(v.strip() for v in key) or key in seen[snapshot]:
            raise ValueError(f"Missing or duplicate record-rule key on CSV line {reader.line_num}")
        seen[snapshot].add(key)
        for field, values in fields.items():
            value = row[field]
            if not value.strip() or value == "All":
                raise ValueError(f"Invalid {field} on CSV line {reader.line_num}")
            values.add(value)
    if not all(fields.values()):
        raise ValueError("No reporting rows")

    if any(keys != seen[current] for keys in seen.values()):
        raise ValueError("Every month must cover the same record-rule pairs")

    # Each parameter list is stored in the source and again on the dashboard.
    # Keep role groups in hierarchy order and sort within each group.
    for name, group in CONTROLS.items():
        choices = ["All"] + [v for field in group for v in sorted(fields[field])]
        for parent, depth in (
            ("datasources/datasource[@name='Parameters']", 4),
            ("dashboards/dashboard/datasource-dependencies[@datasource='Parameters']", 5),
        ):
            members = root.find(f"{parent}/column[@name='{name}']/members")
            if members is None:
                raise ValueError(f"Missing list for {name} under {parent}")
            members.clear()
            for value in dict.fromkeys(choices):
                literal = value.replace('"', '""')
                ET.SubElement(members, "member", value=f'"{literal}"')
            ET.indent(members, level=depth)
            members.tail = "\n" + "  " * (depth - 1)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def build(project=PROJECT):
    project = Path(project)
    data = (project / CSV_PATH).read_bytes()
    xml = render((project / "workbook_template.xml").read_bytes(), data)
    with TemporaryDirectory(dir=project) as tmp:
        folder = Path(tmp)
        (folder / TWB).write_bytes(xml)
        with zipfile.ZipFile(folder / TWBX, "w") as archive:
            for name, content in ((TWB, xml), (CSV_PATH, data)):
                entry = zipfile.ZipInfo(name, ZIP_TIME)
                entry.create_system = 3
                archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(folder / TWBX) as archive:
            if archive.read(TWB) != xml or archive.read(CSV_PATH) != data:
                raise ValueError("Workbook packaging failed")
        for name in (TWB, TWBX):
            (folder / name).replace(project / name)
    return project / TWBX


if __name__ == "__main__":
    result = build()
    print(result.name, hashlib.sha256(result.read_bytes()).hexdigest())
