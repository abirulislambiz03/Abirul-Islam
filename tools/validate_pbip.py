"""Static checks for the generated PBIP project.

    python tools/validate_pbip.py [path-to-microsoft-json-schemas-checkout]

1. Validates every report JSON file against Microsoft's published Fabric schemas
   (needs a local clone of https://github.com/microsoft/json-schemas and `pip install jsonschema`).
2. Lints the TMDL: tab indentation, balanced brackets/quotes in DAX and M, and that every
   [Measure] / Table[Column] referenced in DAX or in a visual actually exists.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "FinancialDashboard"
SM = ROOT / "FinancialDashboard.SemanticModel" / "definition"
RP = ROOT / "FinancialDashboard.Report"
errors = []


def err(msg):
    errors.append(msg)


# ------------------------------------------------------------------ JSON schemas
def validate_json(schema_root: Path):
    import jsonschema
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT7

    base = "https://developer.microsoft.com/json-schemas/"
    resources = []
    for f in schema_root.rglob("*.json"):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        uri = base + f.relative_to(schema_root).as_posix()
        resources.append((uri, Resource.from_contents(doc, default_specification=DRAFT7)))
        if isinstance(doc, dict) and doc.get("$id") and doc["$id"] != uri:
            resources.append((doc["$id"], resources[-1][1]))
    registry = Registry().with_resources(resources)

    files = [ROOT / "FinancialDashboard.pbip", RP / "definition.pbir",
             ROOT / "FinancialDashboard.SemanticModel" / "definition.pbism"]
    files += sorted((RP / "definition").rglob("*.json"))
    count = 0
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        uri = doc.get("$schema")
        if not uri:
            err(f"{f}: no $schema")
            continue
        try:
            schema = registry.contents(uri)
        except Exception:
            err(f"{f}: schema not found locally: {uri}")
            continue
        v = jsonschema.Draft7Validator(schema, registry=registry)
        for e in sorted(v.iter_errors(doc), key=lambda e: list(e.path)):
            err(f"{f.relative_to(ROOT)}: {'/'.join(map(str, e.path))}: {e.message[:300]}")
        count += 1
    print(f"schema-validated {count} JSON files")


# ------------------------------------------------------------------ TMDL
def parse_model():
    tables = {}   # table -> {"columns": set, "measures": {name: expr}}
    for f in sorted((SM / "tables").glob("*.tmdl")):
        text = f.read_text(encoding="utf-8")
        lines = text.split("\n")
        for i, line in enumerate(lines, 1):
            if line.startswith(" "):
                err(f"{f.name}:{i}: indentation uses spaces before content")
        tname = re.match(r"table (?:'((?:[^']|'')+)'|(\S+))", text)
        tname = (tname.group(1) or tname.group(2)).replace("''", "'")
        info = {"columns": set(), "measures": {}}
        current = None
        buf = []
        for line in lines:
            m = re.match(r"^\tcolumn (?:'((?:[^']|'')+)'|(\S+))", line)
            if m:
                info["columns"].add((m.group(1) or m.group(2)).replace("''", "'"))
            m = re.match(r"^\tmeasure (?:'((?:[^']|'')+)'|([^\s=]+)) =(.*)$", line)
            if m:
                if current:
                    info["measures"][current] = "\n".join(buf)
                current = (m.group(1) or m.group(2)).replace("''", "'")
                buf = [m.group(3)]
                continue
            if current is not None:
                if line.startswith("\t\t\t"):
                    buf.append(line)
                else:
                    info["measures"][current] = "\n".join(buf)
                    current = None
        if current:
            info["measures"][current] = "\n".join(buf)
        tables[tname] = info
    return tables


def strip_strings(expr):
    return re.sub(r'"(?:[^"]|"")*"', '""', expr)


def check_balanced(label, expr):
    s = strip_strings(expr)
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack[-1] != pairs[ch]:
                err(f"{label}: unbalanced '{ch}'")
                return
            stack.pop()
    if stack:
        err(f"{label}: unclosed {''.join(stack)}")
    if expr.count('"') % 2:
        err(f"{label}: odd number of double quotes")


def check_dax(tables):
    all_measures = {m for t in tables.values() for m in t["measures"]}
    n = 0
    for t, info in tables.items():
        for name, expr in info["measures"].items():
            n += 1
            label = f"measure [{name}]"
            check_balanced(label, expr)
            s = strip_strings(expr)
            # Table[Column] references
            for m in re.finditer(r"(?:'([^']+)'|\b([A-Za-z_][A-Za-z0-9_]*))\[([^\]]+)\]", s):
                table = m.group(1) or m.group(2)
                column = m.group(3)
                if table not in tables:
                    err(f"{label}: unknown table {table}")
                elif column not in tables[table]["columns"]:
                    err(f"{label}: unknown column {table}[{column}]")
            # bare [Measure] references (not preceded by a table name)
            for m in re.finditer(r"(?<![A-Za-z0-9_'\]])\[([^\]]+)\]", s):
                if m.group(1) not in all_measures:
                    err(f"{label}: unknown measure [{m.group(1)}]")
            for m in re.finditer(r"\bVAR\s+([A-Za-z_][A-Za-z0-9_]*)", s):
                if len(re.findall(r"\b" + re.escape(m.group(1)) + r"\b", s)) < 2:
                    err(f"{label}: variable {m.group(1)} is never used")
            if "RETURN" in s and "VAR" not in s:
                err(f"{label}: RETURN without VAR")
    print(f"linted {n} DAX measures")
    return all_measures


def check_m():
    for f in [SM / "expressions.tmdl"] + sorted((SM / "tables").glob("*.tmdl")):
        text = f.read_text(encoding="utf-8")
        check_balanced(f.name, re.sub(r"//[^\n]*", "", text.replace("///", "#")))
        if text.count(" let") + text.count("\tlet") < text.count(" in\n") + text.count("\tin\n") - 0:
            err(f"{f.name}: let/in mismatch")


def check_visual_fields(tables):
    n = 0
    for f in sorted((RP / "definition" / "pages").rglob("visual.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        text = json.dumps(doc)
        for kind, entity, prop in re.findall(
                r'"(Measure|Column)": \{"Expression": \{"SourceRef": \{"Entity": "([^"]+)"\}\}, "Property": "([^"]+)"\}', text):
            n += 1
            t = tables.get(entity)
            if t is None:
                err(f"{f}: unknown table {entity}")
            elif kind == "Measure" and prop not in t["measures"]:
                err(f"{f.parent.name}: unknown measure {entity}[{prop}]")
            elif kind == "Column" and prop not in t["columns"]:
                err(f"{f.parent.name}: unknown column {entity}[{prop}]")
    print(f"checked {n} field references in visuals")


def check_page_interactions():
    for page in (RP / "definition" / "pages").glob("*/page.json"):
        doc = json.loads(page.read_text(encoding="utf-8"))
        names = {p.name for p in (page.parent / "visuals").iterdir()}
        for vi in doc.get("visualInteractions", []):
            for k in ("source", "target"):
                if vi[k] not in names:
                    err(f"{page}: interaction {k} {vi[k]} does not exist")
        for v in (page.parent / "visuals").glob("*/visual.json"):
            if json.loads(v.read_text())["name"] != v.parent.name:
                err(f"{v}: folder name != visual name")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        validate_json(Path(sys.argv[1]))
    tables = parse_model()
    check_dax(tables)
    check_m()
    check_visual_fields(tables)
    check_page_interactions()
    if errors:
        print(f"\n{len(errors)} problem(s):")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("OK - no problems found")
