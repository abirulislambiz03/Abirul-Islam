# Abirul-Islam
Business Analyst

## Project: Automated Annual Report KPI Dashboard (Power BI)

Drop an annual report's financial statements into a folder as a CSV, click **Refresh**, and the same
six-page dashboard rebuilds itself. There's nothing to remap and no charts to rebuild.

```
your CSV  ─►  Power Query (auto-detect layout, clean numbers, recognise line items)
          ─►  data model (Financials / Years / Companies)
          ─►  113 DAX measures  ─►  6 report pages with 40+ visuals
```

### KPIs calculated

| Group | KPIs |
|---|---|
| Income statement | Revenue, Gross Profit, **Gross Margin %**, **Operating Income (EBIT)**, **Operating Margin %**, **EBITDA**, EBITDA Margin %, **Net Income**, Net Margin %, **EPS**, Effective Tax Rate |
| Cash flow | **Operating Cash Flow (OCF)**, Capital Expenditure, **Free Cash Flow (FCF)**, FCF Margin %, FCF Conversion %, OCF / Net Income, Dividends, Buybacks, Payout % |
| Returns | **ROIC**, **ROE**, ROA, NOPAT, Asset Turnover |
| Leverage & liquidity | **Debt-to-Equity**, **Net Debt / EBITDA**, **Current Ratio**, Quick Ratio, Interest Coverage, Debt to Assets |
| Growth | Revenue / EBITDA / Net Income / EPS / OCF / FCF YoY %, Revenue CAGR |

### Report pages

1. **Executive Overview**: 14 KPI cards, revenue/EBITDA/net income vs. operating margin, margin trends
2. **Profitability & Growth**: revenue-to-net-income columns, YoY growth lines, EPS, gross margin
3. **Cash Flow**: OCF vs capex vs FCF, cash conversion, FCF margin, shareholder returns
4. **Returns & Balance Sheet**: ROIC/ROE/ROA, debt/cash/leverage, liquidity, balance sheet size
5. **KPI Scorecard**: every KPI by year, plus the full statements exactly as loaded from the CSV
6. **Peer Comparison**: side-by-side companies when you load more than one CSV

Every page has a **Company** and **Fiscal year** slicer, synced across pages. The KPI cards show the
selected year (the latest year by default). The trend charts always show every year.

---

## How to use it

**Requirements:** Power BI Desktop (Windows), August 2025 release or newer.

1. Download this repository (green **Code** button → *Download ZIP*) and unzip it.
2. Copy the folder `FinancialDashboard/data` to `C:\FinancialDashboard\data`.
   Or keep it anywhere and change the path in step 4.
3. Double-click **`FinancialDashboard/FinancialDashboard.pbip`** to open it in Power BI Desktop.
4. If your data folder is somewhere else, go to **Home → Transform data → Edit parameters → DataFolder**
   and paste the folder path.
5. Click **Home → Refresh**. The two sample companies appear.
6. To analyse your own annual report, save it as a CSV in that folder and click **Refresh** again.
   You can delete the sample files.
7. Optional: **File → Save As → Power BI file (.pbix)** gives you a single shareable file.

> If Desktop says the report format isn't supported, enable
> **File → Options → Preview features → "Store reports using enhanced metadata format (PBIR)"**
> and restart.

### CSV format

- **One CSV per company.** The file name becomes the company name (`Tesla.csv` → *Tesla*).
  Files starting with `_` or `~` are ignored, so you can keep a template in the folder.
- **First column = line item names, other columns = years.** Headers like `2024`, `FY2024` or
  `31-12-2024` all work, and you can include any number of years.
  The transposed layout (years down the first column, line items across the top) is detected automatically.
- Income statement, balance sheet and cash flow rows can all go in **one file**, in any order.
  Section headings, notes columns and blank rows are ignored.
- Numbers can be written as `1,234`, `(1,234)` for negatives, `$1,234` or `-` for none.
  Use `.` as the decimal separator.
- Keep all money values in the same unit (e.g. millions) and share counts in the same unit.
  EPS stays per share.
- Use [`templates/_TEMPLATE_Financial_Statement.csv`](templates/_TEMPLATE_Financial_Statement.csv)
  as a starting point, or just export the statements from the annual report's Excel/PDF tables.

**Label recognition.** About 270 common annual-report labels are recognised automatically, US GAAP
and IFRS wording included: *Revenue / Net sales / Turnover*, *Cost of sales / COGS*, *Operating
profit / Income from operations*, *Profit for the year*, *Finance costs*, *Borrowings*, *Net cash
generated from operating activities*, *Purchase of property, plant and equipment* and so on.
The matching ignores case, punctuation, a leading *Total*, and anything in brackets. Rows that
aren't recognised are still shown in the statements table on the KPI Scorecard page. To teach it a
new label, add it to `tools/metric_map.py` and re-run the generator. You can also edit the
**Line Item Map** query in Power Query.

**Missing lines.** When a line is missing, the KPI is derived where possible:

| KPI | Uses reported value if present, otherwise |
|---|---|
| Gross Profit | Revenue − Cost of Revenue |
| EBIT | Gross Profit − Operating Expenses, then Pre-tax Income + Interest Expense |
| EBITDA | EBIT + Depreciation & Amortization |
| EPS | Diluted EPS → Basic EPS → Net Income ÷ weighted average shares |
| Free Cash Flow | Operating Cash Flow − Capital Expenditure |
| Total Debt | Short-term Debt + Long-term Debt |

If an input really is missing, the card shows *(Blank)* instead of a guessed number.

### KPI definitions

| KPI | Formula |
|---|---|
| Gross / Operating / Net / EBITDA / FCF margin | metric ÷ Revenue |
| NOPAT | EBIT × (1 − effective tax rate). 25% is used when the tax rate can't be computed or is outside 0–50% |
| Invested Capital | Total Debt + Total Equity − Cash & Short-term Investments |
| ROIC | NOPAT ÷ average Invested Capital (opening + closing ÷ 2; closing only in the first year) |
| ROE / ROA | Net Income ÷ average Total Equity / average Total Assets |
| Debt-to-Equity | Total Debt ÷ Total Equity |
| Net Debt / EBITDA | (Total Debt − Cash & Short-term Investments) ÷ EBITDA |
| Current / Quick Ratio | Current Assets (− Inventory) ÷ Current Liabilities |
| Interest Coverage | EBIT ÷ Interest Expense |
| Revenue CAGR | (Revenue in selected year ÷ first year)^(1 / years) − 1 |

---

## Checking a CSV without Power BI

```bash
python tools/kpi_reference.py "FinancialDashboard/data" --items
```

This prints how every row of each CSV was recognised and the main KPIs per year, using the same
logic as the dashboard. The numbers should match the Power BI cards. With the sample data, Apex
Manufacturing FY2024 shows Revenue 6,480, Gross Margin 40.0%, EBITDA 1,740, ROIC 24.4%,
ROE 25.4%, Debt-to-Equity 0.32x, Net Debt/EBITDA 0.15x and Current Ratio 2.29x.

## Repository layout

```
FinancialDashboard/
  FinancialDashboard.pbip              <- open this in Power BI Desktop
  FinancialDashboard.SemanticModel/    <- data model, Power Query and DAX (TMDL text files)
  FinancialDashboard.Report/           <- report pages and visuals (PBIR JSON files)
  data/                                <- put your CSV files here (2 samples included)
templates/_TEMPLATE_Financial_Statement.csv
tools/
  build_pbip.py      regenerates the whole project (edit KPIs/pages here)
  metric_map.py      recognised line-item labels
  validate_pbip.py   schema + DAX reference checks
  kpi_reference.py   computes the KPIs from a CSV in Python
```

To change the dashboard in code, edit `tools/build_pbip.py` and run `python tools/build_pbip.py`,
then `python tools/validate_pbip.py <path-to-microsoft/json-schemas>`. You can also edit it
visually in Power BI Desktop and save. The project stays in the same text format, so changes are
easy to review in Git.
