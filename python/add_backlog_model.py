"""Add the KPI comparison measures, the two toggle tables and their measures (Dec 2026 backlog).
Desktop owns the model, so this edits the TMDL in place (run with Desktop closed). Stops if already applied.
Usage: python add_backlog_model.py <path to SemanticModel/definition>"""
from pathlib import Path
import sys
import uuid

D = Path(sys.argv[1])
T = D / "tables"
mf = T / "_Measures.tmdl"
s = mf.read_text(encoding="utf-8")
assert "Ctx Default Rate" not in s, "already added"

blocks = []


def m(name, folder, desc, dax, fmt=None, fmt_expr=None):
    lines = [f"\t/// {desc}", f"\tmeasure '{name}' ="]
    for line in dax.strip("\n").split("\n"):
        lines.append("\t\t\t" + line)
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    lines.append(f"\t\tdisplayFolder: {folder}")
    lines.append(f"\t\tlineageTag: {uuid.uuid4()}")
    if fmt_expr:  # an expression child object: it must come last
        lines.append(f"\t\tformatStringDefinition = {fmt_expr}")
    blocks.append("\n".join(lines) + "\n")


def pts(value, book):
    """'+2.1 pts vs book 21.8%' style text."""
    return f"""VAR _v = {value}
VAR _b = {book}
VAR _d = ( _v - _b ) * 100
RETURN
	IF (
		ISBLANK ( _v ), BLANK (),
		IF ( ABS ( _d ) < 0.05, "Same as book (" & FORMAT ( _b, "0.0%" ) & ")",
			FORMAT ( _d, "+0.0;-0.0" ) & " pts vs book " & FORMAT ( _b, "0.0%" ) )
	)"""


C = "8 KPI Context"
# benchmarks: the whole book, ignoring every filter
m("Book Loan Count", C, "Loans in the whole book, ignoring every filter.", "CALCULATE ( [Loan Count], REMOVEFILTERS () )", "#,0")
m("Book Total Loans", C, "Money lent in the whole book, ignoring every filter.", "CALCULATE ( [Total Loans], REMOVEFILTERS () )",
  "\\$#,0;(\\$#,0);\\$#,0")
m("Book Avg Interest Rate", C, "Average interest rate of the whole book.", "CALCULATE ( [Avg Interest Rate], REMOVEFILTERS () )", "0.00%")
m("Book Avg Loan Amount", C, "Average loan of the whole book.", "CALCULATE ( [Avg Loan Amount], REMOVEFILTERS () )",
  "\\$#,0;(\\$#,0);\\$#,0")
m("Book Avg Loan-to-Income", C, "Average loan-to-income of the whole book.", "CALCULATE ( [Avg Loan-to-Income], REMOVEFILTERS () )", "0.0%")

# the context line shown under each KPI value
m("Ctx Loan Count", C, "KPI context: share of all loans in the book.", """VAR _s = DIVIDE ( [Loan Count], [Book Loan Count] )
RETURN IF ( _s >= 0.9995, "All loans in the book", FORMAT ( _s, "0.0%" ) & " of all loans" )""")
m("Ctx Total Loans", C, "KPI context: share of all money lent.", """VAR _s = DIVIDE ( [Total Loans], [Book Total Loans] )
RETURN IF ( _s >= 0.9995, "All money lent", FORMAT ( _s, "0.0%" ) & " of all money lent" )""")
m("Ctx Default Rate", C, "KPI context: default rate vs the whole book, in points.", pts("[Default Rate]", "[Book Default Rate]"))
m("Ctx Defaulted Amount", C, "KPI context: share of the money lent that defaulted.",
  """FORMAT ( [Defaulted Amount Share], "0.0%" ) & " of money lent\"""")
m("Ctx Avg Interest Rate", C, "KPI context: interest rate vs the whole book, in points.",
  pts("[Avg Interest Rate]", "[Book Avg Interest Rate]"))
m("Ctx Avg PD", C, "KPI context: the actual default rate, so the model can be checked against reality.",
  """"Actual rate: " & FORMAT ( [Default Rate], "0.0%" )""")
m("Ctx Avg Loan Amount", C, "KPI context: average loan vs the whole book, in dollars.", """VAR _d = [Avg Loan Amount] - [Book Avg Loan Amount]
RETURN
	IF ( ABS ( _d ) < 50, "Same as book average",
		IF ( _d > 0, "+", "-" ) & "$" & FORMAT ( ABS ( _d ), "#,0" ) & " vs book avg" )""")
m("Ctx Avg Loan-to-Income", C, "KPI context: loan-to-income vs the whole book, in points.",
  pts("[Avg Loan-to-Income]", "[Book Avg Loan-to-Income]"))
m("Ctx Approval Rate", C, "KPI context: approved loans out of all loans.",
  """FORMAT ( [Approved Loans], "#,0" ) & " of " & FORMAT ( [Loan Count], "#,0" ) & " loans\"""")
m("Ctx Default Rate of Approved", C, "KPI context: approved book default rate vs the whole book, in points.",
  pts("[Default Rate of Approved]", "[Book Default Rate]"))
m("Ctx Defaults Avoided", C, "KPI context: share of all defaults the cut-off avoids.",
  """FORMAT ( [Defaults Avoided %], "0%" ) & " of all defaults\"""")
m("Ctx Volume Lost", C, "KPI context: share of the money lent that the cut-off gives up.",
  """FORMAT ( DIVIDE ( [Volume Lost], [Total Loans] ), "0.0%" ) & " of money lent\"""")
m("Ctx Good Loans Declined", C, "KPI context: share of repaid loans that the cut-off declines.",
  """FORMAT ( DIVIDE ( [Good Loans Declined], [Repaid Loans] ), "0.0%" ) & " of repaid loans\"""")

G = "9 Toggles"
SEL = 'SELECTEDVALUE ( \'Chart Metric\'[Chart Metric], "Rate" )'
m("Grade Metric Value", G, "Value for the grade chart: default rate, loans or amount, set by the Rate / Loans / Amount toggle.",
  f"""SWITCH ( {SEL}, "Loans", [Loan Count], "Amount", [Total Loans], [Default Rate] )""",
  fmt_expr=f'SWITCH ( {SEL}, "Loans", "#,0", "Amount", "\\$#,0", "0.0%" )')
m("Grade Chart Title", G, "Title of the grade chart. Changes with the toggle.", f"""VAR _abc = CALCULATE ( [Loan Count], dim_loan_product[Loan Grade] IN {{ "A", "B", "C" }} )
VAR _abcAmt = CALCULATE ( [Total Loans], dim_loan_product[Loan Grade] IN {{ "A", "B", "C" }} )
RETURN
	SWITCH (
		{SEL},
		"Loans", "Loans by grade: A to C hold " & FORMAT ( DIVIDE ( _abc, [Loan Count] ), "0%" ) & " of loans",
		"Amount", "Amount by grade: A to C hold " & FORMAT ( DIVIDE ( _abcAmt, [Total Loans] ), "0%" ),
		"Default rate by loan grade"
	)""")
m("Ctx Approved Volume", C, "KPI context: share of the money lent that the cut-off still approves.",
  """FORMAT ( DIVIDE ( [Approved Volume], [Total Loans] ), "0%" ) & " of money still lent\"""")
m("Ctx Defaulted Amount Avoided", C, "KPI context: share of the defaulted money that the cut-off avoids.",
  """FORMAT ( DIVIDE ( [Defaulted Amount Avoided], [Defaulted Amount] ), "0%" ) & " of defaulted money\"""")
m("Ctx Defaults of Approved", C, "KPI context: default rate of the approved book.",
  """"Rate " & FORMAT ( [Default Rate of Approved], "0.0%" ) & " in approved book\"""")

H = "6 Headlines"
m("Headline Influencers", H, "Dynamic headline for the Key Influencers page.", """VAR _hi = CALCULATE ( [Default Rate], dim_loan_product[Loan Grade] IN { "D", "E", "F", "G" } )
VAR _lo = CALCULATE ( [Default Rate], dim_loan_product[Loan Grade] IN { "A", "B", "C" } )
VAR _rent = CALCULATE ( [Default Rate], dim_borrower[Home Ownership] = "Rent" )
VAR _mort = CALCULATE ( [Default Rate], dim_borrower[Home Ownership] = "Mortgage" )
RETURN
	"Grades D to G default at " & FORMAT ( _hi, "0.0%" ) & " vs " & FORMAT ( _lo, "0.0%" ) & " for A to C. Renters: "
		& FORMAT ( _rent, "0.0%" ) & " vs " & FORMAT ( _mort, "0.0%" ) & " with a mortgage. Click a factor below.\"""")
m("Country Title", H, "Title of the country chart: states the gap between countries honestly.", """VAR _mx = MAXX ( VALUES ( dim_geography[Country] ), [Default Rate] )
VAR _mn = MINX ( VALUES ( dim_geography[Country] ), [Default Rate] )
VAR _gap = ( _mx - _mn ) * 100
RETURN
	"By country: only a " & FORMAT ( _gap, "0.0" ) & " pt gap"
		& IF ( _gap < 2, ", country barely matters", ", worth a look" )""")

anchor = "\tcolumn Column\n"
assert s.count(anchor) == 1
s = s.replace(anchor, "".join(b + "\n" for b in blocks) + anchor)
mf.write_text(s, encoding="utf-8", newline="\n")


def toggle_table(name, values, desc):
    tag = lambda: uuid.uuid4()  # noqa: E731
    rows = ", ".join(f'{{ "{v}", {i + 1} }}' for i, v in enumerate(values))
    txt = f"""/// {desc}
table '{name}'
	lineageTag: {tag()}

	column '{name}'
		dataType: string
		lineageTag: {tag()}
		summarizeBy: none
		sourceColumn: [{name}]
		sortByColumn: '{name} Sort'

		annotation SummarizationSetBy = Automatic

	column '{name} Sort'
		dataType: int64
		isHidden
		formatString: 0
		lineageTag: {tag()}
		summarizeBy: none
		sourceColumn: [{name} Sort]

		annotation SummarizationSetBy = Automatic

	partition '{name}' = calculated
		mode: import
		source = DATATABLE ( "{name}", STRING, "{name} Sort", INTEGER, {{ {rows} }} )

"""
    (T / f"{name}.tmdl").write_text(txt, encoding="utf-8", newline="\n")


toggle_table("Chart Metric", ["Rate", "Loans", "Amount"],
             "Disconnected toggle table: the Rate / Loans / Amount buttons on the grade chart.")
model = D / "model.tmdl"
ms = model.read_text(encoding="utf-8")
ms = ms.replace("ref table _Measures\n", "ref table 'Chart Metric'\nref table _Measures\n")
model.write_text(ms, encoding="utf-8", newline="\n")
print(f"added {len(blocks)} measures and 2 toggle tables")
