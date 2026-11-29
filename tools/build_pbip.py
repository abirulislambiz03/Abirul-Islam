"""Generates the Power BI Project (PBIP) for the Annual Report KPI Dashboard.

    python tools/build_pbip.py

Writes  FinancialDashboard/FinancialDashboard.pbip  plus the
.SemanticModel (TMDL) and .Report (PBIR) folders next to it.
Everything is deterministic, so re-running produces identical files.
"""
import hashlib
import json
import shutil
import uuid
from pathlib import Path

from metric_map import METRICS, PREFIXES, STATEMENT_ORDER, normalise

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "FinancialDashboard"
NAME = "FinancialDashboard"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"
DEFAULT_FOLDER = r"C:\FinancialDashboard\data"

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
V_VISUAL, V_PAGE, V_REPORT = "2.2.0", "2.0.0", "3.0.0"


def guid(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "findash/" + "/".join(parts)))


def short_id(*parts):
    return hashlib.sha1("/".join(parts).encode()).hexdigest()[:20]


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def tmdl_name(name):
    if all(c.isalnum() or c == "_" for c in name) and not name[0].isdigit():
        return name
    return "'" + name.replace("'", "''") + "'"


def indent(text, tabs):
    pad = "\t" * tabs
    return "\n".join(pad + line if line.strip() else "" for line in text.strip("\n").splitlines())


# =====================================================================
#  Power Query (M)
# =====================================================================
def m_string(s):
    return '"' + s.replace('"', '""') + '"'


def line_item_map_m():
    rows = []
    seen = {}
    for i, (key, display, statement, synonyms) in enumerate(METRICS):
        for syn in synonyms + [key, display]:
            n = normalise(syn)
            if n in seen:
                if seen[n] != key:
                    raise ValueError(f"duplicate synonym {n}")
                continue
            seen[n] = key
            rows.append("{" + ", ".join([
                m_string(n), m_string(key), m_string(display), m_string(statement),
                str(STATEMENT_ORDER[statement]), str((i + 1) * 10)]) + "}")
    body = ",\n        ".join(rows)
    return f"""let
    // One row per accepted CSV label (normalised: lower-case, letters and digits only).
    // Add a row here to teach the dashboard a new label.
    Source = #table(
        type table [Synonym = text, Metric = text, #"Line Item" = text, Statement = text, #"Statement Order" = Int64.Type, #"Sort Order" = Int64.Type],
        {{
        {body}
        }})
in
    Source"""


PREFIX_M = "{" + ", ".join("{" + m_string(p) + ", " + str(n) + "}" for p, n in PREFIXES) + "}"

STAGING_M = r"""let
    // ---------- helpers ----------
    Normalize = (t as any) as text =>
        Text.Select(Text.Lower(if t = null then "" else Text.From(t)), {"a".."z", "0".."9"}),

    // Finds a 4-digit year (19xx / 20xx) inside a header such as "2024", "FY2024", "31-12-2024".
    GetYear = (v as any) as nullable number =>
        let
            s = if v = null then "" else Text.From(v),
            n = Text.Length(s),
            pieces = if n < 4 then {} else List.Transform({0..n - 4}, each Text.Middle(s, _, 4)),
            years = List.Select(pieces, each (Text.StartsWith(_, "19") or Text.StartsWith(_, "20"))
                and Text.Length(Text.Select(_, {"0".."9"})) = 4)
        in
            if List.IsEmpty(years) then null else Number.From(List.First(years)),

    // "1,234.5" -> 1234.5 ; "(1,234)" -> -1234 ; "$ 12" -> 12 ; "-", "n/a", "" -> null
    ParseNumber = (v as any) as nullable number =>
        let
            s = if v = null then "" else Text.Trim(Text.From(v)),
            isNegative = Text.Contains(s, "(") and Text.Contains(s, ")"),
            cleaned = Text.Select(s, {"0".."9", ".", "-"}),
            parsed = if cleaned = "" or cleaned = "-" or cleaned = "." then null
                     else try Number.FromText(cleaned, "en-US") otherwise null
        in
            if parsed = null then null else if isNegative then -Number.Abs(parsed) else parsed,

    // Label -> candidate lookup keys (full label, label before "(", common prefixes removed)
    Prefixes = PREFIX_LIST,
    StripOnce = (k as text) as nullable text =>
        let
            hits = List.Select(Prefixes, (p) => Text.StartsWith(k, p{0}) and Text.Length(k) - Text.Length(p{0}) >= p{1})
        in
            if List.IsEmpty(hits) then null else Text.Middle(k, Text.Length(hits{0}{0})),
    Expand = (key as text) as list =>
        List.Generate(
            () => [i = 0, k = key],
            (s) => s[k] <> null and s[i] <= 3,
            (s) => [i = s[i] + 1, k = StripOnce(s[k])],
            (s) => s[k]),
    Candidates = (label as text) as list =>
        List.Combine({Expand(Normalize(label)), Expand(Normalize(Text.BeforeDelimiter(label, "(")))}),

    Map = #"Line Item Map",
    MapLookup = Record.FromList(
        Table.ToRecords(Table.RemoveColumns(Map, {"Synonym"})),
        List.Transform(Map[Synonym], Text.From)),
    FindMetric = (label as text) as nullable record =>
        List.First(List.RemoveNulls(List.Transform(Candidates(label), each Record.FieldOrDefault(MapLookup, _, null))), null),

    // ---------- parse one CSV file into long format ----------
    ParseFile = (content as binary) as table =>
        let
            Raw = Csv.Document(content, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
            Rows = Table.ToRows(Raw),
            CountYears = (values as list) as number => List.Count(List.Select(values, each GetYear(_) <> null)),
            HeaderYears = if List.IsEmpty(Rows) then 0 else CountYears(List.Skip(Rows{0}, 1)),
            FirstColumnYears = if List.IsEmpty(Rows) then 0 else CountYears(List.Skip(List.Transform(Rows, each _{0}), 1)),
            // Years across the top (normal) or years down the first column (transposed) - detected automatically
            Oriented = if HeaderYears >= FirstColumnYears then Rows else Table.ToRows(Table.Transpose(Raw)),
            Header = if List.IsEmpty(Oriented) then {} else Oriented{0},
            YearByColumn = List.Transform(Header, GetYear),
            YearColumns = List.Select(List.Positions(Header), each _ > 0 and YearByColumn{_} <> null),
            Body = List.Skip(Oriented, 1),
            Lines = Table.FromRecords(
                List.Transform(List.Positions(Body), (i) =>
                    let
                        cells = Body{i},
                        label = Text.Trim(if cells{0} = null then "" else Text.From(cells{0})),
                        m = if label = "" then null else FindMetric(label)
                    in
                        [RowIndex = i, Label = label, Cells = cells, MapRow = m,
                         CtxStatement = if m = null then null else m[Statement],
                         CtxStatementOrder = if m = null then null else m[#"Statement Order"],
                         CtxSort = if m = null then null else m[#"Sort Order"]]),
                type table [RowIndex = number, Label = text, Cells = list, MapRow = any,
                            CtxStatement = any, CtxStatementOrder = any, CtxSort = any]),
            NonEmpty = Table.SelectRows(Lines, each [Label] <> ""),
            // Unrecognised rows inherit the statement of the closest recognised row above them
            Filled = Table.FillDown(NonEmpty, {"CtxStatement", "CtxStatementOrder", "CtxSort"}),
            Described = Table.AddColumn(Filled, "Info", each
                if [MapRow] <> null then [MapRow]
                else [Metric = [Label], #"Line Item" = [Label],
                      Statement = if [CtxStatement] = null then "Other" else [CtxStatement],
                      #"Statement Order" = if [CtxStatementOrder] = null then 9 else [CtxStatementOrder],
                      #"Sort Order" = if [CtxSort] = null then 995 else [CtxSort] + 5]),
            WithValues = Table.AddColumn(Described, "Values", (r) =>
                List.Transform(YearColumns, (c) =>
                    [Year = YearByColumn{c}, Value = ParseNumber(if c < List.Count(r[Cells]) then r[Cells]{c} else null)])),
            Slim = Table.SelectColumns(WithValues, {"RowIndex", "Info", "Values"}),
            ExpandedInfo = Table.ExpandRecordColumn(Slim, "Info",
                {"Metric", "Line Item", "Statement", "Statement Order", "Sort Order"}),
            ExpandedList = Table.ExpandListColumn(ExpandedInfo, "Values"),
            ExpandedValues = Table.ExpandRecordColumn(ExpandedList, "Values", {"Year", "Value"}),
            Result = Table.SelectRows(ExpandedValues, each [Year] <> null and [Value] <> null)
        in
            Result,

    // ---------- every CSV in the folder = one company ----------
    Files = Folder.Files(DataFolder),
    CsvFiles = Table.SelectRows(Files, each Text.Lower([Extension]) = ".csv"
        and not Text.StartsWith([Name], "~") and not Text.StartsWith([Name], "_")),
    WithCompany = Table.AddColumn(CsvFiles, "Company", each
        Text.Trim(Text.Replace(Text.BeforeDelimiter([Name], ".", {0, RelativePosition.FromEnd}), "_", " ")), type text),
    Parsed = Table.AddColumn(WithCompany, "Data", each ParseFile([Content])),
    Selected = Table.SelectColumns(Parsed, {"Company", "Data"}),
    Combined = Table.ExpandTableColumn(Selected, "Data",
        {"RowIndex", "Metric", "Line Item", "Statement", "Statement Order", "Sort Order", "Year", "Value"}),

    // ---------- if a line item appears twice for the same year, the first one in the file wins ----------
    Sorted = Table.Buffer(Table.Sort(Combined, {{"Company", Order.Ascending}, {"RowIndex", Order.Ascending}})),
    Grouped = Table.Group(Sorted, {"Company", "Year", "Metric"}, {{"First", each Table.First(_), type record}}),
    Deduped = Table.ExpandRecordColumn(Table.SelectColumns(Grouped, {"First"}), "First",
        {"Company", "Year", "Metric", "Line Item", "Statement", "Statement Order", "Sort Order", "Value"}),

    // ---------- one sort position per line item (needed for "sort by column") ----------
    SortPerItem = Table.Group(Deduped, {"Line Item"}, {{"Item Sort", each List.Min([Sort Order]), type number}}),
    Joined = Table.NestedJoin(Deduped, {"Line Item"}, SortPerItem, {"Line Item"}, "S", JoinKind.LeftOuter),
    WithSort = Table.ExpandTableColumn(Table.RemoveColumns(Joined, {"Sort Order"}), "S", {"Item Sort"}, {"Sort Order"}),
    Typed = Table.TransformColumnTypes(WithSort, {
        {"Company", type text}, {"Year", Int64.Type}, {"Metric", type text}, {"Line Item", type text},
        {"Statement", type text}, {"Statement Order", Int64.Type}, {"Sort Order", Int64.Type}, {"Value", type number}})
in
    Typed""".replace("PREFIX_LIST", PREFIX_M)


# =====================================================================
#  DAX measures
# =====================================================================
FMT_MONEY = "#,0"
FMT_DEC = "#,0.00"
FMT_PCT = "0.0%"
FMT_X = r"#,0.00\x"

measures = []  # (name, expression, format, folder, hidden, description)


def M(name, expr, fmt=None, folder=None, hidden=False, desc=None):
    measures.append((name, expr.strip("\n"), fmt, folder, hidden, desc))


def build_measures():
    # ---- context helpers ----
    M("Selected Company", "SELECTEDVALUE ( Companies[Company], MIN ( Companies[Company] ) )",
      folder="0. Info", desc="Company shown on the cards: the slicer selection, or the first company alphabetically.")
    M("Selected Year", """
VAR _company = [Selected Company]
RETURN
    CALCULATE ( MAX ( Financials[Year] ), Companies[Company] = _company )""",
      "0", "0. Info", desc="Fiscal year shown on the cards: the slicer selection, or the latest year in the CSV.")
    M("Dashboard Title", """
VAR _company = [Selected Company]
VAR _year = [Selected Year]
RETURN
    IF (
        ISBLANK ( _company ),
        "Annual Report KPI Dashboard - put a CSV in the data folder and click Refresh",
        _company & "  |  FY" & FORMAT ( _year, "0" ) & "  |  Annual Report KPIs"
    )""", folder="0. Info")
    M("Years Loaded", """
VAR _company = [Selected Company]
RETURN
    CALCULATE ( DISTINCTCOUNT ( Financials[Year] ), REMOVEFILTERS ( Years ), Companies[Company] = _company )""",
      "0", "0. Info")
    M("Reported Value", """
VAR _company = [Selected Company]
RETURN
    CALCULATE ( SUM ( Financials[Value] ), Companies[Company] = _company )""",
      FMT_DEC, "0. Info", desc="Raw value from the CSV (used by the Financial Statements matrix).")

    # ---- one hidden base measure per standard line item ----
    for key, display, statement, _ in METRICS:
        M(f"_{key}", f"""
VAR _company = [Selected Company]
VAR _year = [Selected Year]
RETURN
    IF (
        NOT ISBLANK ( _year ),
        CALCULATE (
            SUM ( Financials[Value] ),
            Financials[Metric] = "{key}",
            Years[Year] = _year,
            Companies[Company] = _company
        )
    )""", FMT_DEC, "9. Base line items", hidden=True, desc=f"{display} as reported in the CSV for the selected company and year.")

    IS, CF, BS = "1. Income Statement", "2. Cash Flow", "3. Balance Sheet"
    RET, LEV, GRO = "4. Returns", "5. Leverage & Liquidity", "6. Growth"

    # ---- income statement ----
    M("Revenue", "[_Revenue]", FMT_MONEY, IS)
    M("Cost of Revenue", "ABS ( [_CostOfRevenue] )", FMT_MONEY, IS)
    M("Gross Profit", """
COALESCE (
    [_GrossProfit],
    IF ( NOT ISBLANK ( [_Revenue] ) && NOT ISBLANK ( [_CostOfRevenue] ), [_Revenue] - ABS ( [_CostOfRevenue] ) )
)""", FMT_MONEY, IS, desc="Reported gross profit, otherwise Revenue - Cost of Revenue.")
    M("Gross Margin %", "DIVIDE ( [Gross Profit], [Revenue] )", FMT_PCT, IS)
    M("Operating Expenses", "ABS ( [_OperatingExpenses] )", FMT_MONEY, IS)
    M("EBIT", """
VAR _reported = [_OperatingIncome]
VAR _fromGrossProfit =
    IF ( NOT ISBLANK ( [Gross Profit] ) && NOT ISBLANK ( [_OperatingExpenses] ), [Gross Profit] - ABS ( [_OperatingExpenses] ) )
VAR _fromPretax =
    IF ( NOT ISBLANK ( [_PretaxIncome] ), [_PretaxIncome] + ABS ( [_InterestExpense] ) )
RETURN
    COALESCE ( _reported, _fromGrossProfit, _fromPretax )""", FMT_MONEY, IS,
      desc="Operating income (EBIT). Falls back to Gross Profit - Operating Expenses, then Pre-tax Income + Interest.")
    M("Operating Margin %", "DIVIDE ( [EBIT], [Revenue] )", FMT_PCT, IS)
    M("Depreciation & Amortization", "ABS ( [_DepreciationAmortization] )", FMT_MONEY, IS)
    M("EBITDA", """
COALESCE (
    [_EBITDA],
    IF ( NOT ISBLANK ( [EBIT] ) && NOT ISBLANK ( [Depreciation & Amortization] ), [EBIT] + [Depreciation & Amortization] )
)""", FMT_MONEY, IS, desc="Reported EBITDA, otherwise EBIT + Depreciation & Amortization.")
    M("EBITDA Margin %", "DIVIDE ( [EBITDA], [Revenue] )", FMT_PCT, IS)
    M("Interest Expense", "ABS ( [_InterestExpense] )", FMT_MONEY, IS)
    M("Pre-Tax Income", "[_PretaxIncome]", FMT_MONEY, IS)
    M("Income Tax Expense", "ABS ( [_IncomeTax] )", FMT_MONEY, IS)
    M("Effective Tax Rate %", "DIVIDE ( ABS ( [_IncomeTax] ), [_PretaxIncome] )", FMT_PCT, IS)
    M("Tax Rate Used %", """
VAR _rate = [Effective Tax Rate %]
RETURN
    IF ( NOT ISBLANK ( _rate ) && _rate >= 0 && _rate <= 0.5, _rate, 0.25 )""", FMT_PCT, IS,
      desc="Effective tax rate used for NOPAT; 25% if it cannot be calculated or is outside 0-50%.")
    M("Net Income", "[_NetIncome]", FMT_MONEY, IS)
    M("Net Margin %", "DIVIDE ( [Net Income], [Revenue] )", FMT_PCT, IS)
    M("EPS", """
COALESCE (
    [_EPSDiluted],
    [_EPSBasic],
    DIVIDE ( [Net Income], [_SharesDiluted] ),
    DIVIDE ( [Net Income], [_SharesBasic] )
)""", FMT_DEC, IS, desc="Diluted EPS as reported, else basic EPS, else Net Income / weighted average shares.")

    # ---- cash flow ----
    M("Operating Cash Flow", "[_OperatingCashFlow]", FMT_MONEY, CF)
    M("Capital Expenditure", "ABS ( [_CapitalExpenditure] )", FMT_MONEY, CF)
    M("Free Cash Flow", """
COALESCE (
    [_FreeCashFlow],
    IF (
        NOT ISBLANK ( [Operating Cash Flow] ) && NOT ISBLANK ( [Capital Expenditure] ),
        [Operating Cash Flow] - [Capital Expenditure]
    )
)""", FMT_MONEY, CF, desc="Reported FCF, otherwise Operating Cash Flow - Capital Expenditure.")
    M("FCF Margin %", "DIVIDE ( [Free Cash Flow], [Revenue] )", FMT_PCT, CF)
    M("FCF Conversion %", "DIVIDE ( [Free Cash Flow], [Net Income] )", FMT_PCT, CF, desc="Free Cash Flow / Net Income.")
    M("OCF to Net Income", "DIVIDE ( [Operating Cash Flow], [Net Income] )", FMT_X, CF, desc="Cash conversion: Operating Cash Flow / Net Income.")
    M("Investing Cash Flow", "[_InvestingCashFlow]", FMT_MONEY, CF)
    M("Financing Cash Flow", "[_FinancingCashFlow]", FMT_MONEY, CF)
    M("Dividends Paid", "ABS ( [_DividendsPaid] )", FMT_MONEY, CF)
    M("Share Buybacks", "ABS ( [_ShareRepurchases] )", FMT_MONEY, CF)
    M("Dividend Payout %", "DIVIDE ( [Dividends Paid], [Net Income] )", FMT_PCT, CF)

    # ---- balance sheet ----
    M("Cash & ST Investments", "[_Cash] + [_ShortTermInvestments]", FMT_MONEY, BS)
    M("Total Debt", "COALESCE ( [_TotalDebt], [_ShortTermDebt] + [_LongTermDebt] )", FMT_MONEY, BS,
      desc="Reported total debt, otherwise Short-Term Debt + Long-Term Debt.")
    M("Net Debt", """
IF (
    NOT ISBLANK ( [Total Debt] ) || NOT ISBLANK ( [Cash & ST Investments] ),
    [Total Debt] - [Cash & ST Investments]
)""", FMT_MONEY, BS, desc="Total Debt - Cash & Short-Term Investments (negative = net cash).")
    M("Total Assets", "[_TotalAssets]", FMT_MONEY, BS)
    M("Total Equity", "[_TotalEquity]", FMT_MONEY, BS)
    M("Total Liabilities", """
COALESCE (
    [_TotalLiabilities],
    IF ( NOT ISBLANK ( [_TotalAssets] ) && NOT ISBLANK ( [_TotalEquity] ), [_TotalAssets] - [_TotalEquity] )
)""", FMT_MONEY, BS)
    M("Current Assets", "[_CurrentAssets]", FMT_MONEY, BS)
    M("Current Liabilities", "[_CurrentLiabilities]", FMT_MONEY, BS)
    M("Inventory", "[_Inventory]", FMT_MONEY, BS)
    M("Invested Capital", """
IF ( NOT ISBLANK ( [Total Equity] ), [Total Debt] + [Total Equity] - [Cash & ST Investments] )""",
      FMT_MONEY, BS, desc="Total Debt + Total Equity - Cash & Short-Term Investments.")

    # ---- prior-year helpers ----
    def prior_year(base, fmt, folder, hidden=True):
        M(f"{base} PY", f"""
VAR _year = [Selected Year]
RETURN
    IF ( NOT ISBLANK ( _year ), CALCULATE ( [{base}], REMOVEFILTERS ( Years ), Years[Year] = _year - 1 ) )""",
          fmt, folder, hidden=hidden)

    for base in ["Invested Capital", "Total Equity", "Total Assets"]:
        prior_year(base, FMT_MONEY, BS)
        M(f"Avg {base}", f"""
VAR _current = [{base}]
VAR _prior = [{base} PY]
RETURN
    IF ( ISBLANK ( _prior ), _current, DIVIDE ( _current + _prior, 2 ) )""", FMT_MONEY, BS, hidden=True,
          desc=f"Average of opening and closing {base} (closing only for the first year).")

    # ---- returns ----
    M("NOPAT", "IF ( NOT ISBLANK ( [EBIT] ), [EBIT] * ( 1 - [Tax Rate Used %] ) )", FMT_MONEY, RET,
      desc="Net operating profit after tax = EBIT x (1 - tax rate).")
    M("ROIC %", """
VAR _capital = [Avg Invested Capital]
RETURN
    IF ( _capital > 0, DIVIDE ( [NOPAT], _capital ) )""", FMT_PCT, RET,
      desc="Return on Invested Capital = NOPAT / average (Debt + Equity - Cash).")
    M("ROE %", """
VAR _equity = [Avg Total Equity]
RETURN
    IF ( _equity > 0, DIVIDE ( [Net Income], _equity ) )""", FMT_PCT, RET, desc="Net Income / average Total Equity.")
    M("ROA %", """
VAR _assets = [Avg Total Assets]
RETURN
    IF ( _assets > 0, DIVIDE ( [Net Income], _assets ) )""", FMT_PCT, RET, desc="Net Income / average Total Assets.")
    M("Asset Turnover", "DIVIDE ( [Revenue], [Avg Total Assets] )", FMT_X, RET)

    # ---- leverage & liquidity ----
    M("Debt-to-Equity", "DIVIDE ( [Total Debt], [Total Equity] )", FMT_X, LEV)
    M("Net Debt / EBITDA", """
VAR _ebitda = [EBITDA]
RETURN
    IF ( _ebitda > 0, DIVIDE ( [Net Debt], _ebitda ) )""", FMT_X, LEV)
    M("Current Ratio", "DIVIDE ( [Current Assets], [Current Liabilities] )", FMT_X, LEV)
    M("Quick Ratio", """
IF (
    NOT ISBLANK ( [Current Assets] ),
    DIVIDE ( [Current Assets] - [Inventory], [Current Liabilities] )
)""", FMT_X, LEV, desc="(Current Assets - Inventory) / Current Liabilities.")
    M("Interest Coverage", """
VAR _interest = [Interest Expense]
RETURN
    IF ( _interest > 0, DIVIDE ( [EBIT], _interest ) )""", FMT_X, LEV, desc="EBIT / Interest Expense.")
    M("Debt to Assets %", "DIVIDE ( [Total Debt], [Total Assets] )", FMT_PCT, LEV)

    # ---- growth ----
    for base in ["Revenue", "EBITDA", "Net Income", "EPS", "Operating Cash Flow", "Free Cash Flow"]:
        prior_year(base, FMT_DEC if base == "EPS" else FMT_MONEY, GRO)
        M(f"{base} YoY %", f"""
VAR _current = [{base}]
VAR _prior = [{base} PY]
RETURN
    IF ( NOT ISBLANK ( _current ) && NOT ISBLANK ( _prior ) && _prior <> 0, DIVIDE ( _current - _prior, ABS ( _prior ) ) )""",
          FMT_PCT, GRO)
    M("Revenue CAGR %", """
VAR _company = [Selected Company]
VAR _last = [Selected Year]
VAR _first =
    CALCULATE (
        MIN ( Financials[Year] ),
        REMOVEFILTERS ( Years ),
        Companies[Company] = _company,
        Financials[Metric] = "Revenue"
    )
VAR _endValue = [Revenue]
VAR _startValue = CALCULATE ( [Revenue], REMOVEFILTERS ( Years ), Years[Year] = _first )
VAR _periods = _last - _first
RETURN
    IF ( _periods > 0 && _startValue > 0 && _endValue > 0, ( _endValue / _startValue ) ^ ( 1 / _periods ) - 1 )""",
      FMT_PCT, GRO, desc="Compound annual revenue growth from the first year in the CSV to the selected year.")


# =====================================================================
#  TMDL writers
# =====================================================================
def col(name, dtype, table, source=None, fmt=None, hidden=False, sort_by=None, summarize="none"):
    lines = [f"\tcolumn {tmdl_name(name)}", f"\t\tdataType: {dtype}"]
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    if hidden:
        lines.append("\t\tisHidden")
    lines.append(f"\t\tlineageTag: {guid(table, 'col', name)}")
    lines.append(f"\t\tsummarizeBy: {summarize}")
    lines.append(f"\t\tsourceColumn: {source or name}")
    if sort_by:
        lines.append(f"\t\tsortByColumn: {tmdl_name(sort_by)}")
    lines.append("")
    lines.append("\t\tannotation SummarizationSetBy = Automatic")
    return "\n".join(lines)


def m_partition(name, expr):
    return f"\tpartition {tmdl_name(name)} = m\n\t\tmode: import\n\t\tsource =\n{indent(expr, 4)}"


def table_tmdl(name, columns, partition_m, extra=""):
    parts = [f"table {tmdl_name(name)}", f"\tlineageTag: {guid(name)}", ""]
    if extra:
        parts += [extra, ""]
    for c in columns:
        parts += [c, ""]
    parts += [m_partition(name, partition_m), "", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(parts)


def measure_tmdl(name, expr, fmt, folder, hidden, desc):
    lines = []
    if desc:
        lines.append(f"\t/// {desc}")
    if "\n" in expr:
        lines.append(f"\tmeasure {tmdl_name(name)} =")
        lines.append(indent(expr, 3))
    else:
        lines.append(f"\tmeasure {tmdl_name(name)} = {expr}")
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    if hidden:
        lines.append("\t\tisHidden")
    if folder:
        lines.append(f"\t\tdisplayFolder: {folder}")
    lines.append(f"\t\tlineageTag: {guid('measure', name)}")
    return "\n".join(lines)


def build_semantic_model():
    d = SM / "definition"
    write_json(SM / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {}})
    write_json(SM / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": guid("sm-logical")}})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n\n")

    tables = ["Financials", "Years", "Companies", "KPIs"]
    write(d / "model.tmdl", "\n".join([
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        "queryGroup Parameters",
        "",
        "\tannotation PBI_QueryGroupOrder = 0",
        "",
        "queryGroup 'Data Preparation'",
        "",
        "\tannotation PBI_QueryGroupOrder = 1",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
        'annotation PBI_QueryOrder = ["DataFolder","Line Item Map","FinancialsStaging","Financials","Years","Companies","KPIs"]',
        "",
        'annotation PBI_ProTooling = ["DevMode"]',
        "",
    ] + [f"ref table {tmdl_name(t)}" for t in tables]) + "\n\n")

    write(d / "expressions.tmdl", "\n".join([
        "/// Folder that holds your annual-report CSV files (one CSV per company).",
        f'expression DataFolder = "{DEFAULT_FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {guid('expr', 'DataFolder')}",
        "\tqueryGroup: Parameters",
        "",
        "\tannotation PBI_ResultType = Text",
        "",
        "/// Maps the many ways annual reports label a line item to one standard metric.",
        "expression 'Line Item Map' =",
        indent(line_item_map_m(), 2),
        f"\tlineageTag: {guid('expr', 'LineItemMap')}",
        "\tqueryGroup: 'Data Preparation'",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
        "/// Reads every CSV in DataFolder and turns it into Company / Year / Line Item / Value rows.",
        "expression FinancialsStaging =",
        indent(STAGING_M, 2),
        f"\tlineageTag: {guid('expr', 'FinancialsStaging')}",
        "\tqueryGroup: 'Data Preparation'",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]))

    t = d / "tables"
    write(t / "Financials.tmdl", table_tmdl("Financials", [
        col("Company", "string", "Financials"),
        col("Year", "int64", "Financials", fmt="0", hidden=True),
        col("Statement", "string", "Financials", sort_by="Statement Order"),
        col("Statement Order", "int64", "Financials", fmt="0", hidden=True),
        col("Line Item", "string", "Financials", sort_by="Sort Order"),
        col("Sort Order", "int64", "Financials", fmt="0", hidden=True),
        col("Metric", "string", "Financials", hidden=True),
        col("Value", "double", "Financials", fmt=FMT_DEC, summarize="sum"),
    ], "let\n    Source = FinancialsStaging\nin\n    Source"))

    write(t / "Years.tmdl", table_tmdl("Years", [
        col("Year", "int64", "Years", fmt="0"),
        col("Year Label", "string", "Years", sort_by="Year"),
    ], """let
    Source = Table.Distinct(Table.SelectColumns(FinancialsStaging, {"Year"})),
    Labelled = Table.AddColumn(Source, "Year Label", each "FY" & Text.From([Year]), type text),
    Sorted = Table.Sort(Labelled, {{"Year", Order.Ascending}})
in
    Sorted"""))

    write(t / "Companies.tmdl", table_tmdl("Companies", [
        col("Company", "string", "Companies"),
    ], """let
    Source = Table.Distinct(Table.SelectColumns(FinancialsStaging, {"Company"})),
    Sorted = Table.Sort(Source, {{"Company", Order.Ascending}})
in
    Sorted"""))

    build_measures()
    kpi_cols = [col("KPI Table", "string", "KPIs", hidden=True)]
    measure_block = "\n\n".join(measure_tmdl(*m) for m in measures)
    write(t / "KPIs.tmdl", table_tmdl("KPIs", kpi_cols,
                                      'let\n    Source = #table(type table [#"KPI Table" = text], {})\nin\n    Source',
                                      extra=measure_block))

    write(d / "relationships.tmdl", "\n".join([
        f"relationship {guid('rel', 'year')}",
        "\tfromColumn: Financials.Year",
        "\ttoColumn: Years.Year",
        "",
        f"relationship {guid('rel', 'company')}",
        "\tfromColumn: Financials.Company",
        "\ttoColumn: Companies.Company",
        "",
    ]))


# =====================================================================
#  Report (PBIR)
# =====================================================================
def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + v.replace("'", "''") + "'"}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def measure_field(name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "KPIs"}}, "Property": name}}


def column_field(table, name):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def proj(field, table, name):
    return {"field": field, "queryRef": f"{table}.{name}", "nativeQueryRef": name}


def mproj(name):
    return proj(measure_field(name), "KPIs", name)


def cproj(table, name):
    return proj(column_field(table, name), table, name)


YEAR_AXIS = ("Years", "Year Label")


def title_obj(text):
    return {"title": [{"properties": {
        "show": lit(True), "text": lit(text), "fontSize": lit(12), "bold": lit(True),
        "fontColor": color("#1B2631")}}]}


class Page:
    def __init__(self, key, display):
        self.key = key
        self.name = short_id("page", key)
        self.display = display
        self.visuals = []      # (name, json)
        self.interactions = []
        self.z = 0

    def add(self, kind, x, y, w, h, visual, tag=None):
        name = short_id(self.key, str(len(self.visuals)), kind)
        self.z += 1000
        body = {
            "$schema": f"{SCHEMA}/item/report/definition/visualContainer/{V_VISUAL}/schema.json",
            "name": name,
            "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
            "visual": visual,
        }
        self.visuals.append((name, body, tag))
        return name


def card(measure):
    return {
        "visualType": "card",
        "query": {"queryState": {"Values": {"projections": [mproj(measure)]}}},
        "objects": {
            "labels": [{"properties": {"fontSize": lit(20), "color": color("#1F4E79")}}],
            "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10), "color": color("#5D6D7E")}}],
        },
        "visualContainerObjects": {"title": [{"properties": {"show": lit(False)}}]},
        "drillFilterOtherVisuals": True,
    }


def title_card():
    return {
        "visualType": "card",
        "query": {"queryState": {"Values": {"projections": [mproj("Dashboard Title")]}}},
        "objects": {
            "labels": [{"properties": {"fontSize": lit(18), "color": color("#FFFFFF"), "bold": lit(True)}}],
            "categoryLabels": [{"properties": {"show": lit(False)}}],
        },
        "visualContainerObjects": {
            "title": [{"properties": {"show": lit(False)}}],
            "background": [{"properties": {"show": lit(True), "color": color("#1F4E79"), "transparency": lit(0)}}],
        },
        "drillFilterOtherVisuals": True,
    }


def slicer(table, column, title, group):
    return {
        "visualType": "slicer",
        "query": {
            "queryState": {"Values": {"projections": [cproj(table, column)]}},
            "sortDefinition": {"sort": [{"field": column_field(table, column), "direction": "Descending" if table == "Years" else "Ascending"}],
                               "isDefaultSort": True},
        },
        "objects": {
            "data": [{"properties": {"mode": lit("Dropdown")}}],
            "selection": [{"properties": {"strictSingleSelect": lit(True), "selectAllCheckboxEnabled": lit(False)}}],
            "header": [{"properties": {"show": lit(True), "text": lit(title), "fontColor": color("#1B2631")}}],
        },
        "visualContainerObjects": {"title": [{"properties": {"show": lit(False)}}]},
        "syncGroup": {"groupName": group, "fieldChanges": True, "filterChanges": True},
        "drillFilterOtherVisuals": True,
    }


def chart(kind, title, y=None, y2=None, category=YEAR_AXIS, labels=False):
    state = {"Category": {"projections": [cproj(*category)]}}
    if y:
        state["Y"] = {"projections": [mproj(m) for m in y]}
    if y2:
        state["Y2"] = {"projections": [mproj(m) for m in y2]}
    sort_field = column_field(*category)
    objects = {"legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]}
    if kind in ("lineChart", "lineClusteredColumnComboChart"):
        objects["lineStyles"] = [{"properties": {"showMarker": lit(True), "strokeWidth": lit(3)}}]
    if labels:
        objects["labels"] = [{"properties": {"show": lit(True)}}]
    if category == YEAR_AXIS:
        objects["categoryAxis"] = [{"properties": {"axisType": lit("Categorical")}}]
    return {
        "visualType": kind,
        "query": {
            "queryState": state,
            "sortDefinition": {"sort": [{"field": sort_field, "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": objects,
        "visualContainerObjects": title_obj(title),
        "drillFilterOtherVisuals": True,
    }


def table_visual(title, measures_, by=YEAR_AXIS):
    return {
        "visualType": "tableEx",
        "query": {
            "queryState": {"Values": {"projections": [cproj(*by)] + [mproj(m) for m in measures_]}},
            "sortDefinition": {"sort": [{"field": column_field(*by), "direction": "Ascending"}], "isDefaultSort": True},
        },
        "objects": {"columnHeaders": [{"properties": {"bold": lit(True), "fontColor": color("#FFFFFF"), "backColor": color("#1F4E79")}}]},
        "visualContainerObjects": title_obj(title),
        "drillFilterOtherVisuals": True,
    }


def statements_matrix():
    return {
        "visualType": "pivotTable",
        "query": {
            "queryState": {
                "Rows": {"projections": [cproj("Financials", "Statement"), cproj("Financials", "Line Item")]},
                "Columns": {"projections": [cproj("Years", "Year Label")]},
                "Values": {"projections": [mproj("Reported Value")]},
            },
        },
        "objects": {
            "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}],
            "columnHeaders": [{"properties": {"bold": lit(True), "fontColor": color("#FFFFFF"), "backColor": color("#1F4E79")}}],
            "rowHeaders": [{"properties": {"stepped": lit(True)}}],
        },
        "visualContainerObjects": title_obj("Financial statements as loaded from the CSV"),
        "drillFilterOtherVisuals": True,
    }


GAP = 10
LEFT = 20
WIDTH = 1240


def header(page):
    page.add("title", LEFT, 12, 760, 56, title_card(), tag="header")
    page.add("slicer", 790, 12, 230, 56, slicer("Companies", "Company", "Company", "CompanySync"), tag="company")
    page.add("slicer", 1030, 12, 230, 56, slicer("Years", "Year Label", "Fiscal year", "YearSync"), tag="year")


def card_row(page, y, names, h=82):
    n = len(names)
    w = (WIDTH - GAP * (n - 1)) / n
    for i, m in enumerate(names):
        page.add("card", round(LEFT + i * (w + GAP)), y, round(w), h, card(m), tag="card")


def grid(page, y, h, visuals, cols=2):
    w = (WIDTH - GAP * (cols - 1)) / cols
    for i, v in enumerate(visuals):
        page.add("chart", round(LEFT + (i % cols) * (w + GAP)), y + (i // cols) * (h + GAP), round(w), h, v, tag="chart")


def build_pages():
    pages = []

    p = Page("overview", "Executive Overview")
    header(p)
    card_row(p, 80, ["Revenue", "Gross Margin %", "EBIT", "Operating Margin %", "EBITDA", "Net Income", "EPS"])
    card_row(p, 172, ["Operating Cash Flow", "Free Cash Flow", "ROIC %", "ROE %", "Debt-to-Equity", "Net Debt / EBITDA", "Current Ratio"])
    grid(p, 266, 444, [
        chart("lineClusteredColumnComboChart", "Revenue, EBITDA & Net Income vs. Operating Margin",
              y=["Revenue", "EBITDA", "Net Income"], y2=["Operating Margin %"]),
        chart("lineChart", "Margin trends", y=["Gross Margin %", "Operating Margin %", "EBITDA Margin %", "Net Margin %"]),
    ])
    pages.append(p)

    p = Page("profitability", "Profitability & Growth")
    header(p)
    card_row(p, 80, ["Revenue YoY %", "Revenue CAGR %", "EBITDA Margin %", "Net Margin %", "EPS YoY %", "Effective Tax Rate %"])
    grid(p, 172, 264, [
        chart("clusteredColumnChart", "Revenue to Net Income", y=["Revenue", "Gross Profit", "EBIT", "EBITDA", "Net Income"]),
        chart("lineChart", "Year-over-year growth", y=["Revenue YoY %", "EBITDA YoY %", "Net Income YoY %", "EPS YoY %"]),
        chart("clusteredColumnChart", "Earnings per share", y=["EPS"], labels=True),
        chart("lineClusteredColumnComboChart", "Gross profit vs. gross margin", y=["Gross Profit"], y2=["Gross Margin %"]),
    ])
    pages.append(p)

    p = Page("cashflow", "Cash Flow")
    header(p)
    card_row(p, 80, ["Operating Cash Flow", "Capital Expenditure", "Free Cash Flow", "FCF Margin %", "FCF Conversion %", "Dividend Payout %"])
    grid(p, 172, 264, [
        chart("clusteredColumnChart", "Operating cash flow, capex & free cash flow",
              y=["Operating Cash Flow", "Capital Expenditure", "Free Cash Flow"]),
        chart("lineClusteredColumnComboChart", "Cash conversion (OCF vs. net income)",
              y=["Net Income", "Operating Cash Flow"], y2=["OCF to Net Income"]),
        chart("lineChart", "FCF margin & FCF conversion", y=["FCF Margin %", "FCF Conversion %"]),
        chart("clusteredColumnChart", "Returned to shareholders", y=["Dividends Paid", "Share Buybacks"]),
    ])
    pages.append(p)

    p = Page("returns", "Returns & Balance Sheet")
    header(p)
    card_row(p, 80, ["ROIC %", "ROE %", "ROA %", "Debt-to-Equity", "Net Debt / EBITDA", "Current Ratio", "Interest Coverage"])
    grid(p, 172, 264, [
        chart("lineChart", "Return on capital", y=["ROIC %", "ROE %", "ROA %"]),
        chart("lineClusteredColumnComboChart", "Debt, cash & leverage",
              y=["Total Debt", "Cash & ST Investments", "Net Debt"], y2=["Net Debt / EBITDA"]),
        chart("clusteredColumnChart", "Liquidity", y=["Current Ratio", "Quick Ratio"], labels=True),
        chart("clusteredColumnChart", "Balance sheet size", y=["Total Assets", "Total Liabilities", "Total Equity"]),
    ])
    pages.append(p)

    p = Page("scorecard", "KPI Scorecard")
    header(p)
    p.add("table", LEFT, 80, WIDTH, 300, table_visual("KPI scorecard by fiscal year", [
        "Revenue", "Revenue YoY %", "Gross Margin %", "EBIT", "Operating Margin %", "EBITDA", "Net Income",
        "EPS", "Operating Cash Flow", "Free Cash Flow", "ROIC %", "ROE %", "Debt-to-Equity",
        "Net Debt / EBITDA", "Current Ratio"]), tag="chart")
    p.add("matrix", LEFT, 390, WIDTH, 320, statements_matrix(), tag="chart")
    pages.append(p)

    p = Page("peers", "Peer Comparison")
    header(p)
    company = ("Companies", "Company")
    grid(p, 80, 310, [
        chart("clusteredColumnChart", "Revenue, EBITDA & net income by company",
              y=["Revenue", "EBITDA", "Net Income"], category=company),
        chart("clusteredColumnChart", "Margins by company",
              y=["Gross Margin %", "Operating Margin %", "Net Margin %"], category=company, labels=True),
        chart("clusteredColumnChart", "Returns by company", y=["ROIC %", "ROE %"], category=company, labels=True),
        chart("clusteredColumnChart", "Leverage & liquidity by company",
              y=["Debt-to-Equity", "Net Debt / EBITDA", "Current Ratio"], category=company, labels=True),
    ])
    p.peer = True
    pages.append(p)
    return pages


def build_report():
    if RP.exists():
        shutil.rmtree(RP)
    d = RP / "definition"
    write_json(RP / "definition.pbir", {
        "$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(RP / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": guid("report-logical")}})
    write_json(d / "version.json", {
        "$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0"})

    theme_name = "FinancialDashboardTheme"
    theme_file = f"{theme_name}.json"
    write_json(RP / "StaticResources" / "RegisteredResources" / theme_file, theme())
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/{V_REPORT}/schema.json",
        "themeCollection": {"customTheme": {
            "name": theme_file,
            "reportVersionAtImport": {"visual": V_VISUAL, "page": V_PAGE, "report": V_REPORT},
            "type": "RegisteredResources"}},
        "resourcePackages": [{
            "name": "RegisteredResources", "type": "RegisteredResources",
            "items": [{"name": theme_file, "path": theme_file, "type": "CustomTheme"}]}],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True},
    })

    pages = build_pages()
    write_json(d / "pages" / "pages.json", {
        "$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p.name for p in pages],
        "activePageName": pages[0].name})
    for p in pages:
        names = {tag: [n for n, _, t in p.visuals if t == tag] for tag in ("year", "company", "chart")}
        interactions = []
        # The fiscal-year slicer drives the KPI cards only; trend charts always show every year.
        for slicer_name in names["year"]:
            for target in names["chart"]:
                if not getattr(p, "peer", False):
                    interactions.append({"source": slicer_name, "target": target, "type": "NoFilter"})
        # On the peer page every company is shown side by side.
        if getattr(p, "peer", False):
            for slicer_name in names["company"]:
                for target in names["chart"]:
                    interactions.append({"source": slicer_name, "target": target, "type": "NoFilter"})
        page_json = {
            "$schema": f"{SCHEMA}/item/report/definition/page/{V_PAGE}/schema.json",
            "name": p.name,
            "displayName": p.display,
            "displayOption": "FitToPage",
            "height": 720,
            "width": 1280,
        }
        if interactions:
            page_json["visualInteractions"] = interactions
        write_json(d / "pages" / p.name / "page.json", page_json)
        for name, body, _ in p.visuals:
            write_json(d / "pages" / p.name / "visuals" / name / "visual.json", body)


def theme():
    return {
        "name": "Financial Dashboard",
        "dataColors": ["#1F4E79", "#2E86C1", "#F39C12", "#27AE60", "#C0392B", "#8E44AD", "#16A085", "#7F8C8D"],
        "good": "#27AE60", "neutral": "#F39C12", "bad": "#C0392B",
        "background": "#FFFFFF", "foreground": "#1B2631", "tableAccent": "#1F4E79",
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "Segoe UI Semibold", "color": "#1F4E79"},
            "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": "#1B2631"},
            "header": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": "#1B2631"},
            "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": "#5D6D7E"},
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": "#D6DCE4"}}, "radius": 8}],
                "dropShadow": [{"show": False}],
            }},
            "page": {"*": {
                "background": [{"color": {"solid": {"color": "#F2F4F7"}}, "transparency": 0}],
                "outspace": [{"color": {"solid": {"color": "#F2F4F7"}}, "transparency": 0}],
            }},
        },
    }


def build_pbip():
    write_json(OUT / f"{NAME}.pbip", {
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    write(OUT / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")


if __name__ == "__main__":
    if SM.exists():
        shutil.rmtree(SM)
    build_semantic_model()
    build_report()
    build_pbip()
    print(f"Wrote {OUT}  ({len(measures)} measures)")
