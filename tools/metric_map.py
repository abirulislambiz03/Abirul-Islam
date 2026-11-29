"""Standard line items recognised by the dashboard and the CSV labels that map to them.

Labels are matched after normalisation: lower-case, keep only a-z and 0-9.
Prefixes such as "total", "less", "add", "net" are also tried with and without,
so "Total revenue" and "Revenue" both match "revenue". Text in brackets is
ignored as a fallback ("Net income (loss)" -> "Net income").

To teach the dashboard a new label, add it to the synonyms list below and
re-run tools/build_pbip.py (or edit the 'Line Item Map' query in Power BI).
"""

# (metric key, display name, statement, [synonyms])
INCOME = "Income Statement"
BALANCE = "Balance Sheet"
CASHFLOW = "Cash Flow Statement"

STATEMENT_ORDER = {INCOME: 1, BALANCE: 2, CASHFLOW: 3}

METRICS = [
    # ---------------- Income statement ----------------
    ("Revenue", "Revenue", INCOME, [
        "revenue", "revenues", "netrevenue", "netrevenues", "sales", "netsales",
        "turnover", "revenuefromoperations", "operatingrevenue", "operatingrevenues",
        "revenuefromcontractswithcustomers", "salesrevenue", "grossrevenue"]),
    ("CostOfRevenue", "Cost of Revenue", INCOME, [
        "costofrevenue", "costofrevenues", "costofsales", "costofgoodssold", "cogs",
        "costofgoodsandservicessold", "costofproductssold", "costofsalesandservices"]),
    ("GrossProfit", "Gross Profit", INCOME, [
        "grossprofit", "grossincome", "grossprofitloss"]),
    ("SGA", "SG&A Expenses", INCOME, [
        "sellinggeneralandadministrative", "sellinggeneralandadministrativeexpenses",
        "sga", "sellingandadministrativeexpenses", "generalandadministrativeexpenses",
        "distributionandadministrativeexpenses", "administrativeexpenses"]),
    ("RnD", "R&D Expenses", INCOME, [
        "researchanddevelopment", "researchanddevelopmentexpenses", "rd",
        "researchanddevelopmentcosts"]),
    ("OperatingExpenses", "Operating Expenses", INCOME, [
        "operatingexpenses", "opex"]),
    ("OperatingIncome", "Operating Income (EBIT)", INCOME, [
        "operatingincome", "operatingprofit", "ebit", "incomefromoperations",
        "operatingincomeloss", "profitfromoperations", "operatingprofitloss",
        "resultsfromoperatingactivities", "earningsbeforeinterestandtax",
        "earningsbeforeinterestandtaxes", "operatingearnings"]),
    ("DepreciationAmortization", "Depreciation & Amortization", INCOME, [
        "depreciationandamortization", "depreciationamortization", "da",
        "depreciationandamortisation", "depreciationamortisation", "depreciation",
        "depreciationdepletionandamortization"]),
    ("EBITDA", "EBITDA", INCOME, ["ebitda"]),
    ("InterestExpense", "Interest Expense", INCOME, [
        "interestexpense", "interestexpenses", "financecosts", "financecost",
        "interestexpensenet", "financeexpense", "financeexpenses", "interestcost"]),
    ("PretaxIncome", "Pre-Tax Income", INCOME, [
        "incomebeforetax", "incomebeforetaxes", "incomebeforeincometax",
        "incomebeforeincometaxes", "profitbeforetax", "profitbeforeincometax",
        "pretaxincome", "earningsbeforetax", "earningsbeforetaxes", "ebt",
        "profitlossbeforetax", "incomelossbeforeincometaxes"]),
    ("IncomeTax", "Income Tax Expense", INCOME, [
        "incometaxexpense", "incometax", "provisionforincometaxes", "taxexpense",
        "incometaxes", "incometaxexpensebenefit", "taxation", "incometaxprovision",
        "provisionforincometax"]),
    ("NetIncome", "Net Income", INCOME, [
        "netincome", "netprofit", "netearnings", "profitfortheyear", "profitfortheperiod",
        "netincomeloss", "profitaftertax", "pat", "profitloss", "profitlossfortheyear",
        "netincomeattributabletoshareholders", "netincomeattributabletocommonshareholders",
        "profitattributabletoownersoftheparent", "profitattributabletoshareholders",
        "netincomeattributabletocompany", "netprofitaftertax"]),
    ("EPSBasic", "EPS (Basic)", INCOME, [
        "basiceps", "epsbasic", "basicearningspershare", "earningspersharebasic",
        "basicearningspershareinusd"]),
    ("EPSDiluted", "EPS (Diluted)", INCOME, [
        "dilutedeps", "epsdiluted", "dilutedearningspershare", "earningspersharediluted",
        "eps", "earningspershare"]),
    ("SharesBasic", "Weighted Avg. Shares (Basic)", INCOME, [
        "basicshares", "weightedaveragebasicshares", "weightedaveragesharesbasic",
        "sharesoutstanding", "weightedaverageshares", "sharesoutstandingbasic",
        "weightedaveragenumberofshares", "weightedaveragesharesoutstandingbasic",
        "basicweightedaverageshares"]),
    ("SharesDiluted", "Weighted Avg. Shares (Diluted)", INCOME, [
        "dilutedshares", "weightedaveragedilutedshares", "dilutedweightedaverageshares",
        "weightedaveragesharesdiluted", "sharesoutstandingdiluted",
        "dilutedsharesoutstanding", "weightedaveragesharesoutstandingdiluted",
        "dilutedweightedaveragesharesoutstanding"]),
    # ---------------- Balance sheet ----------------
    ("Cash", "Cash & Equivalents", BALANCE, [
        "cash", "cashandcashequivalents", "cashandequivalents", "cashcashequivalents",
        "cashandbankbalances", "cashandcashequivalentsatendofyear"]),
    ("ShortTermInvestments", "Short-Term Investments", BALANCE, [
        "shortterminvestments", "marketablesecurities", "currentinvestments",
        "shortterminvestment", "currentmarketablesecurities", "othershortterminvestments"]),
    ("AccountsReceivable", "Accounts Receivable", BALANCE, [
        "accountsreceivable", "tradereceivables", "receivables", "accountsreceivablenet",
        "tradeandotherreceivables", "tradeaccountsreceivable"]),
    ("Inventory", "Inventory", BALANCE, ["inventory", "inventories", "stock", "stocks"]),
    ("CurrentAssets", "Current Assets", BALANCE, ["currentassets"]),
    ("PPE", "Property, Plant & Equipment", BALANCE, [
        "propertyplantandequipment", "ppe", "propertyplantandequipmentnet", "netppe",
        "fixedassets", "propertyandequipment", "propertyandequipmentnet"]),
    ("TotalAssets", "Total Assets", BALANCE, ["assets"]),
    ("AccountsPayable", "Accounts Payable", BALANCE, [
        "accountspayable", "tradepayables", "tradeandotherpayables", "tradeaccountspayable"]),
    ("CurrentLiabilities", "Current Liabilities", BALANCE, ["currentliabilities"]),
    ("ShortTermDebt", "Short-Term Debt", BALANCE, [
        "shorttermdebt", "currentportionoflongtermdebt", "shorttermborrowings",
        "currentdebt", "currentborrowings", "borrowingscurrent", "commercialpaper",
        "currentportionofborrowings", "shorttermloans"]),
    ("LongTermDebt", "Long-Term Debt", BALANCE, [
        "longtermdebt", "longtermborrowings", "noncurrentborrowings", "borrowingsnoncurrent",
        "longtermdebtnoncurrent", "noncurrentdebt", "longtermloans",
        "longtermdebtlesscurrentportion"]),
    ("TotalDebt", "Total Debt", BALANCE, ["debt", "borrowings", "totalborrowings", "loansandborrowings"]),
    ("TotalLiabilities", "Total Liabilities", BALANCE, ["liabilities"]),
    ("TotalEquity", "Total Equity", BALANCE, [
        "equity", "shareholdersequity", "stockholdersequity", "shareholdersfunds",
        "equityattributabletoownersoftheparent", "networth", "ownersequity",
        "equityattributabletoshareholders", "commonshareholdersequity"]),
    ("RetainedEarnings", "Retained Earnings", BALANCE, ["retainedearnings", "accumulatedprofits"]),
    # ---------------- Cash flow statement ----------------
    ("OperatingCashFlow", "Operating Cash Flow", CASHFLOW, [
        "operatingcashflow", "cashfromoperations", "cashfromoperatingactivities",
        "cashprovidedbyoperatingactivities", "cashflowfromoperatingactivities",
        "cashflowsfromoperatingactivities", "cashgeneratedfromoperatingactivities",
        "ocf", "cashprovidedbyusedinoperatingactivities", "cashflowfromoperations",
        "cashinflowfromoperatingactivities", "operatingactivities",
        "cashfromusedinoperatingactivities"]),
    ("CapitalExpenditure", "Capital Expenditure", CASHFLOW, [
        "capitalexpenditure", "capitalexpenditures", "capex",
        "purchasesofpropertyplantandequipment", "purchaseofpropertyplantandequipment",
        "paymentsforpropertyplantandequipment", "additionstopropertyplantandequipment",
        "paymentsforacquisitionofpropertyplantandequipment", "purchaseoffixedassets",
        "purchasesofpropertyandequipment", "purchaseofpropertyandequipment"]),
    ("FreeCashFlow", "Free Cash Flow", CASHFLOW, ["freecashflow", "fcf"]),
    ("InvestingCashFlow", "Investing Cash Flow", CASHFLOW, [
        "cashusedininvestingactivities", "investingcashflow", "cashfrominvesting",
        "cashfrominvestingactivities", "cashflowfrominvestingactivities",
        "cashflowsfrominvestingactivities", "cashprovidedbyusedininvestingactivities",
        "investingactivities", "cashfromusedininvestingactivities"]),
    ("FinancingCashFlow", "Financing Cash Flow", CASHFLOW, [
        "cashusedinfinancingactivities", "financingcashflow", "cashfromfinancing",
        "cashfromfinancingactivities", "cashflowfromfinancingactivities",
        "cashflowsfromfinancingactivities", "cashprovidedbyusedinfinancingactivities",
        "financingactivities", "cashfromusedinfinancingactivities"]),
    ("DividendsPaid", "Dividends Paid", CASHFLOW, [
        "dividendspaid", "dividends", "paymentsofdividends", "cashdividendspaid",
        "dividendspaidtoshareholders", "dividendpaid"]),
    ("ShareRepurchases", "Share Buybacks", CASHFLOW, [
        "repurchaseofcommonstock", "sharerepurchases", "buybacks", "sharebuybacks",
        "repurchasesofcommonstock", "purchaseoftreasuryshares", "repurchaseofshares",
        "purchaseoftreasurystock", "commonstockrepurchased"]),
]

# Prefixes stripped when looking up a label, e.g. "Total current assets" -> "currentassets".
# (prefix, minimum length of what remains) - "net" needs a long remainder so that
# "Net debt" / "Net cash" are NOT read as "Debt" / "Cash".
PREFIXES = [("total", 1), ("less", 1), ("add", 1), ("net", 8)]


def normalise(text: str) -> str:
    return "".join(ch for ch in (text or "").lower() if ch.isascii() and ch.isalnum())


def lookup_table():
    """Return {synonym: (key, display, statement, statement_order, sort_order)}; fails on duplicates."""
    table = {}
    for i, (key, display, statement, synonyms) in enumerate(METRICS):
        row = (key, display, statement, STATEMENT_ORDER[statement], (i + 1) * 10)
        for syn in synonyms + [normalise(key), normalise(display)]:
            syn = normalise(syn)
            if syn in table and table[syn][0] != key:
                raise ValueError(f"Synonym '{syn}' maps to both {table[syn][0]} and {key}")
            table[syn] = row
    return table


def candidates(label: str):
    """Same lookup order as the Power Query code."""
    base = [normalise(label), normalise(label.split("(")[0])]
    out = []
    for k in base:
        out.append(k)
        for _ in range(3):
            for p, min_rest in PREFIXES:
                if k.startswith(p) and len(k) - len(p) >= min_rest:
                    k = k[len(p):]
                    out.append(k)
                    break
            else:
                break
    return out
