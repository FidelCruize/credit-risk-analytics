"""
p01 Credit Risk: writes the Power BI semantic model as PBIP / TMDL text files.

Why a script: TMDL is plain text, so the whole model (tables, Power Query, relationships,
measures, what-if parameter) can be written, reviewed and version controlled like code.
After it runs, open powerbi\\p01_credit_risk.pbip in Power BI Desktop and click Refresh.

It only (re)writes the SemanticModel folder and the .pbip file. The Report folder is written
by build_report.py. Once you start editing the model in Desktop, Desktop becomes the owner of
these files: do NOT re-run this script after that, or your Desktop edits are overwritten.

Run from the repo root:
    .venv\\Scripts\\python projects\\01-banking-fintech\\p01-credit-risk\\python\\build_semantic_model.py
"""
from pathlib import Path
import json
import re

PROJECT = Path(__file__).resolve().parents[1]
PBI = PROJECT / "powerbi"
NAME = "p01_credit_risk"
SM = PBI / f"{NAME}.SemanticModel"
DEF = SM / "definition"


def tabs(text: str) -> str:
    """Write TMDL with 4-space indents here, convert every leading 4 spaces to one TAB."""
    out = []
    for line in text.strip("\n").split("\n"):
        m = re.match(r"^((?: {4})*)", line)
        lead = len(m.group(1)) // 4
        out.append("\t" * lead + line[lead * 4:])
    return "\n".join(out) + "\n"


def qn(name: str) -> str:
    """Quote a TMDL object name when it has spaces or symbols."""
    return f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ column helper
def col(name, dtype, src=None, hidden=False, fmt=None, sort_by=None, summarize="none",
        category=None, desc=None):
    lines = []
    if desc:
        lines.append(f"    /// {desc}")
    q = f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name
    lines.append(f"    column {q}")
    lines.append(f"        dataType: {dtype}")
    if fmt:
        lines.append(f"        formatString: {fmt}")
    if hidden:
        lines.append("        isHidden")
    if category:
        lines.append(f"        dataCategory: {category}")
    lines.append(f"        summarizeBy: {summarize}")
    lines.append(f"        sourceColumn: {src or name}")
    if sort_by:
        sq = f"'{sort_by}'" if re.search(r"[^A-Za-z0-9_]", sort_by) else sort_by
        lines.append(f"        sortByColumn: {sq}")
    lines.append("")
    lines.append("        annotation SummarizationSetBy = User")
    lines.append("")
    return "\n".join(lines)


def m_partition(table, m_code):
    body = "\n".join("            " + l if l.strip() else "" for l in m_code.strip("\n").split("\n"))
    return f"""
    partition {table} = m
        mode: import
        source =
{body}
"""


# ------------------------------------------------------------------ tables
TABLES = {}

# ---------- fact_loan
TABLES["fact_loan"] = "table fact_loan\n\n" + "\n".join([
    col("Borrower Key", "int64", hidden=True),
    col("Geography Key", "int64", hidden=True),
    col("Loan Product Key", "int64", hidden=True),
    col("Loan ID", "string", hidden=True, desc="Degenerate key: the client ID (one loan per client). Joins to model_scores."),
    col("Loan Amount", "double", fmt="#,0", desc="Original loan amount."),
    col("Interest Rate", "double", fmt="0.00%", desc="Interest rate as a fraction (0.115 = 11.5%). Blank for 3,116 loans."),
    col("Income", "double", fmt="#,0", desc="Borrower annual income."),
    col("Loan to Income", "double", fmt="0.0%", desc="Loan amount / income. The trusted ratio (rule R7)."),
    col("Debt to Income", "double", fmt="0.0%", desc="SIMULATED in the source data. Label any finding as simulated."),
    col("Past Delinquencies", "int64", fmt="0"),
    col("Is Default", "int64", fmt="0", hidden=True, desc="1 = defaulted, 0 = repaid / current."),
    col("Defaulted Amount", "double", fmt="#,0", hidden=True, desc="Loan amount when the loan defaulted, else 0."),
    col("Loan Outcome", "string", desc="Defaulted or Repaid. Text version of Is Default for Key Influencers."),
    col("Loan Amount Band", "string", sort_by="Loan Amount Band Sort"),
    col("Loan Amount Band Sort", "int64", hidden=True),
    col("Interest Rate Band", "string", sort_by="Interest Rate Band Sort"),
    col("Interest Rate Band Sort", "int64", hidden=True),
    col("LTI Band", "string", sort_by="LTI Band Sort", desc="Loan-to-income band."),
    col("LTI Band Sort", "int64", hidden=True),
    col("DTI Band", "string", sort_by="DTI Band Sort", desc="Debt-to-income band (SIMULATED data)."),
    col("DTI Band Sort", "int64", hidden=True),
    col("DQ Flag", "int64", hidden=True, desc="0 = clean row, 1 = at least one data quality flag."),
    col("Rate Missing Flag", "int64", hidden=True),
]) + m_partition("fact_loan", """
let
    Source = Sql.Database(SqlServer, SqlDatabase),
    fact = Source{[Schema = "p01", Item = "fact_loan"]}[Data],
    KeepColumns = Table.SelectColumns(fact, {
        "borrower_key", "geography_key", "loan_product_key", "loan_id",
        "loan_amount", "loan_int_rate", "person_income", "loan_to_income_ratio",
        "debt_to_income_ratio", "past_delinquencies", "is_default", "defaulted_amount",
        "loan_amount_band", "loan_amount_band_sort", "int_rate_band", "int_rate_band_sort",
        "lti_band", "dti_band", "dq_flag", "flag_int_rate_missing"}),
    RateAsFraction = Table.TransformColumns(KeepColumns, {{"loan_int_rate", each if _ = null then null else _ / 100, type number}}),
    AddLtiSort = Table.AddColumn(RateAsFraction, "lti_band_sort", each
        if [lti_band] = "Under 10%" then 1 else if [lti_band] = "10-20%" then 2
        else if [lti_band] = "20-30%" then 3 else if [lti_band] = "30-40%" then 4
        else if [lti_band] = "40%+" then 5 else 99, Int64.Type),
    AddDtiSort = Table.AddColumn(AddLtiSort, "dti_band_sort", each
        if [dti_band] = "Under 20%" then 1 else if [dti_band] = "20-40%" then 2
        else if [dti_band] = "40-60%" then 3 else if [dti_band] = "60-80%" then 4
        else if [dti_band] = "80%+" then 5 else 99, Int64.Type),
    AddOutcome = Table.AddColumn(AddDtiSort, "loan_outcome", each if [is_default] = 1 then "Defaulted" else "Repaid", type text),
    Typed = Table.TransformColumnTypes(AddOutcome, {
        {"borrower_key", Int64.Type}, {"geography_key", Int64.Type}, {"loan_product_key", Int64.Type},
        {"loan_id", type text}, {"loan_amount", type number}, {"loan_int_rate", type number},
        {"person_income", type number}, {"loan_to_income_ratio", type number},
        {"debt_to_income_ratio", type number}, {"past_delinquencies", Int64.Type},
        {"is_default", Int64.Type}, {"defaulted_amount", type number},
        {"loan_amount_band_sort", Int64.Type}, {"int_rate_band_sort", Int64.Type},
        {"dq_flag", Int64.Type}, {"flag_int_rate_missing", Int64.Type}}),
    Renamed = Table.RenameColumns(Typed, {
        {"borrower_key", "Borrower Key"}, {"geography_key", "Geography Key"},
        {"loan_product_key", "Loan Product Key"}, {"loan_id", "Loan ID"},
        {"loan_amount", "Loan Amount"}, {"loan_int_rate", "Interest Rate"},
        {"person_income", "Income"}, {"loan_to_income_ratio", "Loan to Income"},
        {"debt_to_income_ratio", "Debt to Income"}, {"past_delinquencies", "Past Delinquencies"},
        {"is_default", "Is Default"}, {"defaulted_amount", "Defaulted Amount"},
        {"loan_outcome", "Loan Outcome"},
        {"loan_amount_band", "Loan Amount Band"}, {"loan_amount_band_sort", "Loan Amount Band Sort"},
        {"int_rate_band", "Interest Rate Band"}, {"int_rate_band_sort", "Interest Rate Band Sort"},
        {"lti_band", "LTI Band"}, {"lti_band_sort", "LTI Band Sort"},
        {"dti_band", "DTI Band"}, {"dti_band_sort", "DTI Band Sort"},
        {"dq_flag", "DQ Flag"}, {"flag_int_rate_missing", "Rate Missing Flag"}})
in
    Renamed
""")

# ---------- dim_borrower
TABLES["dim_borrower"] = "table dim_borrower\n\n" + "\n".join([
    col("Borrower Key", "int64", hidden=True),
    col("Client ID", "string", desc="Client identifier from the source file."),
    col("Age", "int64", fmt="0", desc="Blank for 5 impossible ages (rule R1)."),
    col("Age Band", "string", sort_by="Age Band Sort"),
    col("Age Band Sort", "int64", hidden=True),
    col("Gender", "string", desc="For fairness testing only. Never a lending criterion."),
    col("Marital Status", "string", desc="For fairness testing only. Never a lending criterion."),
    col("Education", "string"),
    col("Home Ownership", "string"),
    col("Employment Type", "string"),
    col("Employment Years", "double", fmt="0.0"),
    col("Income Band", "string", sort_by="Income Band Sort"),
    col("Income Band Sort", "int64", hidden=True),
    col("Prior Default", "string", desc="Yes if the credit bureau has a previous default on file."),
    col("Credit History Years", "int64", fmt="0"),
    col("Credit History Band", "string", sort_by="Credit History Band Sort"),
    col("Credit History Band Sort", "int64", hidden=True),
]) + m_partition("dim_borrower", """
let
    Source = Sql.Database(SqlServer, SqlDatabase),
    dim = Source{[Schema = "p01", Item = "dim_borrower"]}[Data],
    RemoveDq = Table.RemoveColumns(dim, {"dq_flag"}),
    AddHistSort = Table.AddColumn(RemoveDq, "credit_history_band_sort", each
        if [credit_history_band] = "2-4 yrs" then 1 else if [credit_history_band] = "5-9 yrs" then 2
        else if [credit_history_band] = "10-14 yrs" then 3 else if [credit_history_band] = "15+ yrs" then 4
        else 99, Int64.Type),
    Typed = Table.TransformColumnTypes(AddHistSort, {
        {"borrower_key", Int64.Type}, {"client_id", type text}, {"person_age", Int64.Type},
        {"age_band_sort", Int64.Type}, {"emp_length_years", type number},
        {"income_band_sort", Int64.Type}, {"credit_history_years", Int64.Type}}),
    Renamed = Table.RenameColumns(Typed, {
        {"borrower_key", "Borrower Key"}, {"client_id", "Client ID"}, {"person_age", "Age"},
        {"age_band", "Age Band"}, {"age_band_sort", "Age Band Sort"}, {"gender", "Gender"},
        {"marital_status", "Marital Status"}, {"education_level", "Education"},
        {"home_ownership", "Home Ownership"}, {"employment_type", "Employment Type"},
        {"emp_length_years", "Employment Years"}, {"income_band", "Income Band"},
        {"income_band_sort", "Income Band Sort"}, {"prior_default_on_file", "Prior Default"},
        {"credit_history_years", "Credit History Years"}, {"credit_history_band", "Credit History Band"},
        {"credit_history_band_sort", "Credit History Band Sort"}})
in
    Renamed
""")

# ---------- dim_geography
TABLES["dim_geography"] = "table dim_geography\n\n" + "\n".join([
    col("Geography Key", "int64", hidden=True),
    col("Country", "string", category="Country"),
    col("State", "string", category="StateOrProvince"),
    col("City", "string", category="City"),
    col("Latitude", "double", category="Latitude", hidden=True),
    col("Longitude", "double", category="Longitude", hidden=True),
]) + m_partition("dim_geography", """
let
    Source = Sql.Database(SqlServer, SqlDatabase),
    dim = Source{[Schema = "p01", Item = "dim_geography"]}[Data],
    Typed = Table.TransformColumnTypes(dim, {
        {"geography_key", Int64.Type}, {"city_latitude", type number}, {"city_longitude", type number}}),
    Renamed = Table.RenameColumns(Typed, {
        {"geography_key", "Geography Key"}, {"country", "Country"}, {"state", "State"},
        {"city", "City"}, {"city_latitude", "Latitude"}, {"city_longitude", "Longitude"}})
in
    Renamed
""")

# ---------- dim_loan_product
TABLES["dim_loan_product"] = "table dim_loan_product\n\n" + "\n".join([
    col("Loan Product Key", "int64", hidden=True),
    col("Loan Intent", "string"),
    col("Loan Grade", "string", sort_by="Grade Sort", desc="Bank's own risk grade, A (safest) to G."),
    col("Grade Sort", "int64", hidden=True),
    col("Grade Tier", "string", sort_by="Grade Tier Sort"),
    col("Grade Tier Sort", "int64", hidden=True),
    col("Loan Term Months", "int64", hidden=True),
    col("Loan Term", "string", sort_by="Loan Term Months"),
]) + m_partition("dim_loan_product", """
let
    Source = Sql.Database(SqlServer, SqlDatabase),
    dim = Source{[Schema = "p01", Item = "dim_loan_product"]}[Data],
    AddTierSort = Table.AddColumn(dim, "grade_tier_sort", each
        if [loan_grade] = "A" or [loan_grade] = "B" then 1
        else if [loan_grade] = "C" then 2
        else if [loan_grade] = "D" or [loan_grade] = "E" then 3 else 4, Int64.Type),
    Typed = Table.TransformColumnTypes(AddTierSort, {
        {"loan_product_key", Int64.Type}, {"loan_grade_sort", Int64.Type}, {"loan_term_months", Int64.Type}}),
    Renamed = Table.RenameColumns(Typed, {
        {"loan_product_key", "Loan Product Key"}, {"loan_intent", "Loan Intent"},
        {"loan_grade", "Loan Grade"}, {"loan_grade_sort", "Grade Sort"}, {"grade_tier", "Grade Tier"},
        {"grade_tier_sort", "Grade Tier Sort"}, {"loan_term_months", "Loan Term Months"},
        {"loan_term_label", "Loan Term"}})
in
    Renamed
""")

# ---------- model_scores
TABLES["model_scores"] = "table model_scores\n\n" + "\n".join([
    col("Client ID", "string", hidden=True),
    col("PD Score", "double", fmt="0.0%", desc="Probability of default from python/credit_scoring.py (logistic regression)."),
    col("Risk Decile", "int64", fmt="0", sort_by=None, desc="1 = lowest predicted risk, 10 = highest. Equal sized groups."),
    col("Risk Decile Label", "string", sort_by="Risk Decile"),
    col("Model Set", "string", desc="train or test (70/30 split)."),
]) + m_partition("model_scores", """
let
    Source = Sql.Database(SqlServer, SqlDatabase),
    scores = Source{[Schema = "p01", Item = "model_scores"]}[Data],
    Typed = Table.TransformColumnTypes(scores, {
        {"client_id", type text}, {"pd_score", type number}, {"risk_decile", Int64.Type}}),
    AddLabel = Table.AddColumn(Typed, "risk_decile_label", each "D" & Text.PadStart(Text.From([risk_decile]), 2, "0"), type text),
    Renamed = Table.RenameColumns(AddLabel, {
        {"client_id", "Client ID"}, {"pd_score", "PD Score"}, {"risk_decile", "Risk Decile"},
        {"risk_decile_label", "Risk Decile Label"}, {"model_set", "Model Set"}})
in
    Renamed
""")

# ---------- what-if parameter
TABLES["Approval Cut-off"] = tabs("""
table 'Approval Cut-off'

    /// What-if parameter: the highest PD the bank is willing to approve.
    measure 'Approval Cut-off Value' = SELECTEDVALUE ( 'Approval Cut-off'[Approval Cut-off], 0.5 )
        formatString: 0%

    column 'Approval Cut-off'
        dataType: double
        formatString: 0%
        summarizeBy: none
        sourceColumn: [Value]

        extendedProperty ParameterMetadata =
                {
                  "version": 0
                }

        annotation SummarizationSetBy = User

    partition 'Approval Cut-off' = calculated
        mode: import
        source = GENERATESERIES ( 0, 1, 0.01 )

    annotation PBI_Id = approval_cutoff_parameter
""")

# ---------- measures
# (name, folder, format, description, DAX)
MEASURES = [
    # 1 Portfolio
    ("Loan Count", "1 Portfolio", "#,0", "Number of loans (one row per loan in fact_loan).",
     "COUNTROWS ( fact_loan )"),
    ("Total Loans", "1 Portfolio", "#,0", "Total original loan amount.",
     "SUM ( fact_loan[Loan Amount] )"),
    ("Avg Loan Amount", "1 Portfolio", "#,0", "Average loan size.",
     "DIVIDE ( [Total Loans], [Loan Count] )"),
    ("Avg Interest Rate", "1 Portfolio", "0.00%", "Average interest rate. Loans with a missing rate are ignored, not counted as zero.",
     "AVERAGE ( fact_loan[Interest Rate] )"),
    ("Avg Loan-to-Income", "1 Portfolio", "0.0%", "Average of loan amount / income per loan.",
     "AVERAGE ( fact_loan[Loan to Income] )"),
    # 2 Risk
    ("Defaults", "2 Risk", "#,0", "Number of defaulted loans.",
     "SUM ( fact_loan[Is Default] )"),
    ("Repaid Loans", "2 Risk", "#,0", "Loans that did not default.",
     "[Loan Count] - [Defaults]"),
    ("Default Rate", "2 Risk", "0.00%", "Defaults / loans.",
     "DIVIDE ( [Defaults], [Loan Count] )"),
    ("Defaulted Amount", "2 Risk", "#,0", "Original amount of defaulted loans (not the actual loss: no recovery data).",
     "SUM ( fact_loan[Defaulted Amount] )"),
    ("Defaulted Amount Share", "2 Risk", "0.0%", "Defaulted amount / total loan amount.",
     "DIVIDE ( [Defaulted Amount], [Total Loans] )"),
    ("Portfolio Default Rate", "2 Risk", "0.00%", "Default rate of everything selected in the slicers, ignoring the visual's own categories. Used as the benchmark line.",
     "CALCULATE ( [Default Rate], ALLSELECTED () )"),
    ("Default Rate Color", "2 Risk", None, "Red when a segment defaults more than the selected portfolio, blue otherwise. Used for conditional bar colours.",
     'IF ( [Default Rate] > [Portfolio Default Rate], "#C0392B", "#1F6F8B" )'),
    # 3 Model
    ("Avg PD", "3 Model", "0.0%", "Average predicted probability of default. RELATED reaches from each loan to its score.",
     "AVERAGEX ( fact_loan, RELATED ( model_scores[PD Score] ) )"),
    ("Predicted Defaults", "3 Model", "#,0", "Sum of PD: the number of defaults the model expects.",
     "SUMX ( fact_loan, RELATED ( model_scores[PD Score] ) )"),
    # 4 Approval Policy
    ("Approved Loans", "4 Approval Policy", "#,0", "Loans whose PD is at or below the cut-off.",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Loan Count], KEEPFILTERS ( model_scores[PD Score] <= _cut ) )"),
    ("Approval Rate", "4 Approval Policy", "0.0%", "Approved loans / all loans.",
     "DIVIDE ( [Approved Loans], [Loan Count] )"),
    ("Approved Volume", "4 Approval Policy", "#,0", "Loan amount that would still be lent.",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Total Loans], KEEPFILTERS ( model_scores[PD Score] <= _cut ) )"),
    ("Defaults of Approved", "4 Approval Policy", "#,0", "Defaults that would still happen inside the approved book.",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Defaults], KEEPFILTERS ( model_scores[PD Score] <= _cut ) )"),
    ("Default Rate of Approved", "4 Approval Policy", "0.00%", "Default rate of the loans that pass the cut-off.",
     "DIVIDE ( [Defaults of Approved], [Approved Loans] )"),
    ("Defaults Avoided", "4 Approval Policy", "#,0", "Defaults among loans the cut-off would decline.",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Defaults], KEEPFILTERS ( model_scores[PD Score] > _cut ) )"),
    ("Defaults Avoided %", "4 Approval Policy", "0.0%", "Share of all defaults that the cut-off would avoid.",
     "DIVIDE ( [Defaults Avoided], [Defaults] )"),
    ("Volume Lost", "4 Approval Policy", "#,0", "Loan amount the cut-off would decline (good and bad loans).",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Total Loans], KEEPFILTERS ( model_scores[PD Score] > _cut ) )"),
    ("Good Loans Declined", "4 Approval Policy", "#,0", "Loans that repaid but would be declined: the cost of being strict.",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Repaid Loans], KEEPFILTERS ( model_scores[PD Score] > _cut ) )"),
    ("Defaulted Amount Avoided", "4 Approval Policy", "#,0", "Defaulted loan amount that the cut-off would decline.",
     "VAR _cut = [Approval Cut-off Value]\nRETURN\n    CALCULATE ( [Defaulted Amount], KEEPFILTERS ( model_scores[PD Score] > _cut ) )"),
    # 5 Data Quality
    ("Clean Rows", "5 Data Quality", "#,0", "Loans with no data quality flag.",
     "CALCULATE ( [Loan Count], fact_loan[DQ Flag] = 0 )"),
    ("Clean Row Share", "5 Data Quality", "0.0%", "Share of loans with no data quality flag.",
     "DIVIDE ( [Clean Rows], [Loan Count] )"),
    # 6 Headlines
    ("Headline Overview", "6 Headlines", None, "Dynamic headline for the Executive Overview page.",
     """VAR _rate = [Default Rate]
VAR _c = CALCULATE ( [Default Rate], dim_loan_product[Loan Grade] = "C" )
VAR _d = CALCULATE ( [Default Rate], dim_loan_product[Loan Grade] = "D" )
RETURN
    FORMAT ( [Defaults], "#,0" ) & " of " & FORMAT ( [Loan Count], "#,0" ) & " loans defaulted ("
        & FORMAT ( _rate, "0.0%" ) & "). Risk jumps " & FORMAT ( DIVIDE ( _d, _c ), "0.0" )
        & "x from grade C (" & FORMAT ( _c, "0.0%" ) & ") to grade D (" & FORMAT ( _d, "0.0%" ) & ")." """.strip()),
    ("Headline Drivers", "6 Headlines", None, "Dynamic headline for the Risk Drivers page.",
     """VAR _hi = CALCULATE ( [Default Rate], fact_loan[LTI Band] = "40%+" )
VAR _lo = CALCULATE ( [Default Rate], fact_loan[LTI Band] = "Under 10%" )
VAR _prior = CALCULATE ( [Default Rate], dim_borrower[Prior Default] = "Yes" )
VAR _noprior = CALCULATE ( [Default Rate], dim_borrower[Prior Default] = "No" )
RETURN
    "Loans worth 40%+ of income default at " & FORMAT ( _hi, "0.0%" ) & " vs " & FORMAT ( _lo, "0.0%" )
        & " under 10%. A prior default on file lifts the rate from " & FORMAT ( _noprior, "0.0%" )
        & " to " & FORMAT ( _prior, "0.0%" ) & "." """.strip()),
    ("Headline Policy", "6 Headlines", None, "Dynamic headline for the Approval Policy page. Moves with the cut-off slider.",
     """VAR _cut = [Approval Cut-off Value]
RETURN
    "At a " & FORMAT ( _cut, "0%" ) & " PD cut-off the bank approves " & FORMAT ( [Approval Rate], "0.0%" )
        & " of loans, avoids " & FORMAT ( [Defaults Avoided], "#,0" ) & " defaults ("
        & FORMAT ( [Defaults Avoided %], "0%" ) & ") and gives up " & FORMAT ( [Volume Lost], "#,0" )
        & " of volume. Approved book default rate: " & FORMAT ( [Default Rate of Approved], "0.0%" ) & "." """.strip()),
    ("Borrower Title", "6 Headlines", None, "Title for the Borrower Detail drill-through page.",
     """IF (
    HASONEVALUE ( dim_borrower[Client ID] ),
    "Borrower " & VALUES ( dim_borrower[Client ID] ) & ": PD " & FORMAT ( [Avg PD], "0.0%" )
        & ", outcome " & IF ( [Defaults] = 1, "Defaulted", "Repaid" ),
    FORMAT ( [Loan Count], "#,0" ) & " borrowers selected: average PD " & FORMAT ( [Avg PD], "0.0%" )
        & ", default rate " & FORMAT ( [Default Rate], "0.0%" )
)"""),
]


def measure_block(name, folder, fmt, desc, dax):
    q = f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name
    lines = [f"    /// {desc}"]
    if "\n" in dax:
        lines.append(f"    measure {q} = ```")
        for l in dax.split("\n"):
            lines.append("            " + l)
        lines.append("            ```")
    else:
        lines.append(f"    measure {q} = {dax}")
    if fmt:
        lines.append(f"        formatString: {fmt}")
    lines.append(f"        displayFolder: {folder}")
    lines.append("")
    return "\n".join(lines)


TABLES["_Measures"] = "table _Measures\n\n" + "\n".join(measure_block(*m) for m in MEASURES) + """
    column Column
        dataType: string
        isHidden
        summarizeBy: none
        isNameInferred
        sourceColumn: [Column]

        annotation SummarizationSetBy = Automatic

    partition _Measures = calculated
        mode: import
        source = ROW ( "Column", BLANK () )
"""

# ------------------------------------------------------------------ model level files
RELATIONSHIPS = """
relationship fact_borrower
    fromColumn: fact_loan.'Borrower Key'
    toColumn: dim_borrower.'Borrower Key'

relationship fact_geography
    fromColumn: fact_loan.'Geography Key'
    toColumn: dim_geography.'Geography Key'

relationship fact_loan_product
    fromColumn: fact_loan.'Loan Product Key'
    toColumn: dim_loan_product.'Loan Product Key'

relationship fact_model_scores
    fromColumn: fact_loan.'Loan ID'
    toColumn: model_scores.'Client ID'
"""

EXPRESSIONS = """
/// SQL Server name. Change here (Transform data > Manage parameters) to point the model at another server.
expression SqlServer = "localhost" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]

    annotation PBI_ResultType = Text

/// Database that holds the p01 schema.
expression SqlDatabase = "PortfolioDB" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]

    annotation PBI_ResultType = Text
"""

TABLE_ORDER = ["fact_loan", "dim_borrower", "dim_geography", "dim_loan_product", "model_scores",
               "Approval Cut-off", "_Measures"]

MODEL = "model Model\n    culture: en-GB\n    defaultPowerBIDataSourceVersion: powerBI_V3\n" \
        "    discourageImplicitMeasures\n    sourceQueryCulture: en-GB\n" \
        "    dataAccessOptions\n        legacyRedirects\n        returnErrorValuesAsNull\n\n" \
        "annotation PBI_QueryOrder = " + json.dumps(["SqlServer", "SqlDatabase"] + TABLE_ORDER[:5]) + "\n\n" + \
        "\n".join("ref table " + qn(t) for t in TABLE_ORDER) + \
        "\n\nref cultureInfo en-GB\n"


def main():
    write(PBI / f"{NAME}.pbip", json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2))
    write(PBI / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    write(SM / "definition.pbism", json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2))
    write(SM / ".platform", json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": "3c1f6f0e-5a0b-4e55-9b1e-7d2b8a1c0001"}}, indent=2))
    write(DEF / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n")
    write(DEF / "model.tmdl", tabs(MODEL))
    write(DEF / "cultures" / "en-GB.tmdl", "cultureInfo en-GB\n")
    write(DEF / "relationships.tmdl", tabs(RELATIONSHIPS))
    write(DEF / "expressions.tmdl", tabs(EXPRESSIONS))
    tdir = DEF / "tables"
    for name, body in TABLES.items():
        write(tdir / f"{name}.tmdl", tabs(body) if not body.startswith("table '") else body)
    print(f"Semantic model written to {SM}")


if __name__ == "__main__":
    main()
