"""Reference implementation of the dashboard logic, for checking a CSV before (or after) loading it.

    python tools/kpi_reference.py FinancialDashboard/data            # every CSV in a folder
    python tools/kpi_reference.py "path/to/My Company.csv" --items   # also list how each row was mapped

It reads CSVs the same way the Power Query code does (auto-detects orientation, parses
"(1,234)" as negative, maps labels via metric_map.py) and computes the same KPIs as the
DAX measures, so the numbers printed here should match the Power BI cards.
"""
import csv
import re
import sys
from pathlib import Path

from metric_map import candidates, lookup_table

LOOKUP = lookup_table()


def get_year(v):
    s = "" if v is None else str(v)
    for i in range(len(s) - 3):
        p = s[i:i + 4]
        if p[:2] in ("19", "20") and p.isdigit():
            return int(p)
    return None


def parse_number(v):
    s = ("" if v is None else str(v)).strip()
    neg = "(" in s and ")" in s
    cleaned = "".join(ch for ch in s if ch.isdigit() or ch in ".-")
    if cleaned in ("", "-", "."):
        return None
    try:
        n = float(cleaned)
    except ValueError:
        return None
    return -abs(n) if neg else n


def find_metric(label):
    for k in candidates(label):
        if k in LOOKUP:
            return LOOKUP[k]
    return None


def parse_file(path: Path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    width = max((len(r) for r in rows), default=0)
    rows = [r + [None] * (width - len(r)) for r in rows]
    if not rows:
        return {}, []
    header_years = sum(get_year(x) is not None for x in rows[0][1:])
    col_years = sum(get_year(r[0]) is not None for r in rows[1:])
    if header_years < col_years:
        rows = [list(c) for c in zip(*rows)]
    header, body = rows[0], rows[1:]
    year_cols = [(i, get_year(h)) for i, h in enumerate(header) if i > 0 and get_year(h) is not None]
    data, mapping = {}, []
    for r in body:
        label = (r[0] or "").strip()
        if not label:
            continue
        m = find_metric(label)
        key = m[0] if m else label
        mapping.append((label, m[1] if m else "(not recognised - shown as-is in the statements table)"))
        for i, y in year_cols:
            v = parse_number(r[i] if i < len(r) else None)
            if v is not None:
                data.setdefault(y, {}).setdefault(key, v)   # first occurrence wins
    return data, mapping


def kpis(data, year):
    d = data.get(year, {})
    p = data.get(year - 1, {})

    def g(k, src=None):
        return (src if src is not None else d).get(k)

    def ab(x):
        return None if x is None else abs(x)

    def div(a, b):
        return None if a is None or b in (None, 0) else a / b

    def add(*xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) if xs else None

    def first(*xs):
        return next((x for x in xs if x is not None), None)

    def calc(src):
        rev = g("Revenue", src)
        gp = first(g("GrossProfit", src),
                   rev - ab(g("CostOfRevenue", src)) if rev is not None and g("CostOfRevenue", src) is not None else None)
        ebit = first(g("OperatingIncome", src),
                     gp - ab(g("OperatingExpenses", src)) if gp is not None and g("OperatingExpenses", src) is not None else None,
                     g("PretaxIncome", src) + (ab(g("InterestExpense", src)) or 0) if g("PretaxIncome", src) is not None else None)
        da = ab(g("DepreciationAmortization", src))
        ebitda = first(g("EBITDA", src), ebit + da if ebit is not None and da is not None else None)
        ni = g("NetIncome", src)
        eps = first(g("EPSDiluted", src), g("EPSBasic", src), div(ni, g("SharesDiluted", src)), div(ni, g("SharesBasic", src)))
        ocf = g("OperatingCashFlow", src)
        capex = ab(g("CapitalExpenditure", src))
        fcf = first(g("FreeCashFlow", src), ocf - capex if ocf is not None and capex is not None else None)
        cash = add(g("Cash", src), g("ShortTermInvestments", src))
        debt = first(g("TotalDebt", src), add(g("ShortTermDebt", src), g("LongTermDebt", src)))
        net_debt = (debt or 0) - (cash or 0) if debt is not None or cash is not None else None
        eq = g("TotalEquity", src)
        ta = g("TotalAssets", src)
        ic = (debt or 0) + eq - (cash or 0) if eq is not None else None
        tax_rate = div(ab(g("IncomeTax", src)), g("PretaxIncome", src))
        tax_used = tax_rate if tax_rate is not None and 0 <= tax_rate <= 0.5 else 0.25
        nopat = ebit * (1 - tax_used) if ebit is not None else None
        return dict(rev=rev, gp=gp, ebit=ebit, ebitda=ebitda, ni=ni, eps=eps, ocf=ocf, capex=capex, fcf=fcf,
                    debt=debt, net_debt=net_debt, eq=eq, ta=ta, ic=ic, nopat=nopat,
                    ca=g("CurrentAssets", src), cl=g("CurrentLiabilities", src))

    c, q = calc(d), calc(p)

    def avg(k):
        return c[k] if q[k] is None or c[k] is None else (c[k] + q[k]) / 2

    def pos(x):
        return x if x is not None and x > 0 else None

    def yoy(k):
        return div(c[k] - q[k], abs(q[k])) if c[k] is not None and q[k] not in (None, 0) else None

    return {
        "Revenue": c["rev"], "Revenue YoY %": yoy("rev"),
        "Gross Margin %": div(c["gp"], c["rev"]),
        "EBIT": c["ebit"], "Operating Margin %": div(c["ebit"], c["rev"]),
        "EBITDA": c["ebitda"], "Net Income": c["ni"], "Net Margin %": div(c["ni"], c["rev"]),
        "EPS": c["eps"],
        "Operating Cash Flow": c["ocf"], "Free Cash Flow": c["fcf"],
        "ROIC %": div(c["nopat"], pos(avg("ic"))),
        "ROE %": div(c["ni"], pos(avg("eq"))),
        "Debt-to-Equity": div(c["debt"], c["eq"]),
        "Net Debt / EBITDA": div(c["net_debt"], pos(c["ebitda"])),
        "Current Ratio": div(c["ca"], c["cl"]),
    }


def fmt(name, v):
    if v is None:
        return "(blank)"
    if name.endswith("%"):
        return f"{v * 100:.1f}%"
    if name in ("Debt-to-Equity", "Net Debt / EBITDA", "Current Ratio"):
        return f"{v:.2f}x"
    if name == "EPS":
        return f"{v:.2f}"
    return f"{v:,.0f}"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    target = Path(args[0]) if args else Path(__file__).resolve().parent.parent / "FinancialDashboard" / "data"
    files = sorted(target.glob("*.csv")) if target.is_dir() else [target]
    files = [f for f in files if not f.name.startswith(("_", "~"))]
    for f in files:
        data, mapping = parse_file(f)
        years = sorted(data)
        print(f"\n=== {f.stem}  (years: {', '.join(map(str, years)) or 'none found'})")
        if "--items" in sys.argv:
            for label, disp in mapping:
                print(f"    {label[:55]:<55} -> {disp}")
        if not years:
            continue
        cols = years
        rows = {y: kpis(data, y) for y in cols}
        names = list(rows[cols[-1]])
        print(f"    {'KPI':<22}" + "".join(f"{'FY' + str(y):>12}" for y in cols))
        for n in names:
            print(f"    {n:<22}" + "".join(f"{fmt(n, rows[y][n]):>12}" for y in cols))


if __name__ == "__main__":
    main()
