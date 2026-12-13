# p01 Credit Risk: Power BI Learning Guide

This guide explains how the Power BI part of p01 was built, in plain English. Every section starts with WHY, then shows HOW, with the real DAX and code from the project. At the end there are exercises (with answers) and a glossary.

Read `LEARNING_GUIDE.md` first: it covers the SQL side (staging view, star schema). This guide starts where that one stops: the tables are in `localhost / PortfolioDB`, schema `p01`, and we now want a report.

## Contents

1. The big picture: what we built and why
2. PBIP and PBIR: a report saved as files
3. Opening the project in Power BI Desktop
4. Getting the data in (Import mode and parameters)
5. The model: relationships, hidden keys, sort-by columns
6. The measures table and the DAX, measure by measure
7. The what-if parameter: Approval Cut-off
8. The pages, visual by visual (8.6: the app-like redesign)
9. Checking the numbers: DAX vs SQL
10. Troubleshooting (including "Required artifact is missing")
11. Exercises with answers
12. Glossary

---

## 1. The big picture

### WHY

A credit manager asks three questions:

1. **How is the book doing?** How many loans, how much money, how many went bad?
2. **What makes a loan go bad?** Which borrower and loan features go with default?
3. **What should we do about it?** If we decline risky applicants, how many defaults do we avoid and how much business do we lose?

Each question is one report page. The third one needs a prediction for every borrower, which is why we built the logistic regression model in Python first (see `model_results.md`, AUC 0.874 on the test set).

### HOW (the flow)

```
Excel file  ->  SQL Server (p01 staging view, star schema)  ->  Python PD model (p01.model_scores)
                                     |                                  |
                                     +------------> Power BI <----------+
                                          Import mode, 5 tables, measures, 3 pages + drill-through
```

---

## 2. PBIP and PBIR: a report saved as files

### WHY

A normal `.pbix` is one zipped file. Git cannot show what changed inside it, and nobody can review it. A **PBIP** (Power BI Project) saves the same report as a folder of plain text files:

- the **model** as TMDL files (one text file per table), and
- the **report** as PBIR JSON (one file per page and one per visual).

That means the model and the pages can be written, read and reviewed like code. It also means a recruiter can open the repo on GitHub and see every measure.

### HOW (the folder)

```
powerbi\
  p01_credit_risk.pbip                 <- double-click this to open
  p01_credit_risk.SemanticModel\
    definition.pbism
    definition\
      model.tmdl, relationships.tmdl, expressions.tmdl
      tables\fact_loan.tmdl, dim_borrower.tmdl, ... _Measures.tmdl, Approval Cut-off.tmdl
  p01_credit_risk.Report\
    definition.pbir                    <- points the report at the model
    definition\
      report.json, version.json
      pages\pages.json
      pages\p1_executive_overview\page.json
      pages\p1_executive_overview\visuals\ov_kpi_0\visual.json   (one folder per visual)
    StaticResources\RegisteredResources\NovaRisk.json            <- custom theme
```

`definition.pbir` is tiny. It just says "my data lives in the folder next door":

```json
"datasetReference": { "byPath": { "path": "../p01_credit_risk.SemanticModel" } }
```

The two Python scripts that wrote these files are `python\build_semantic_model.py` (the model) and `python\build_report.py` (the pages). **Important:** once you start designing in Desktop and press Save, Desktop owns the files. Do not re-run `build_report.py` after that, or it will overwrite your changes.

The `.gitignore` in `powerbi\` keeps `cache.abf` (the imported data) and `localSettings.json` out of Git. Data does not belong in the repo; Desktop refreshes it from SQL.

---

## 3. Opening the project in Power BI Desktop

### WHY

PBIR is still a preview feature in some Desktop versions. If it is switched off, Desktop cannot read the report folder.

### HOW (click by click)

1. Open Power BI Desktop.
2. **File > Options and settings > Options > Preview features.**
3. Tick **Power BI Project (.pbip) save option** and **Store reports using enhanced metadata format (PBIR)** (skip if they are not listed: they are already on in your version).
4. Click **OK** and restart Desktop if it asks.
5. **File > Open > Browse**, go to `projects\01-banking-fintech\p01-credit-risk\powerbi\` and open `p01_credit_risk.pbip`.
6. If a yellow bar says the data is not loaded, click **Refresh** on the Home ribbon. SQL Server must be running on `localhost`.

You should see the title bar say **p01_credit_risk (Power BI Project)** and five page tabs at the bottom. Two of them (Borrower Detail, TT Segment Risk) show a crossed eye icon: they are hidden pages used for drill-through and tooltips.

---

## 4. Getting the data in

### WHY Import mode

Power BI can either copy the data into the file (**Import**) or ask SQL every time a visual changes (**DirectQuery**). We have 32,581 rows, which is tiny. Import is faster, supports every DAX function, and works offline. DirectQuery is for data too big or too fresh to copy.

### WHY parameters for the server name

If the server name is typed into every query, moving to another machine means editing five queries. With two **parameters** you change it once.

### HOW

In `expressions.tmdl`:

```
expression SqlServer = "localhost" meta [IsParameterQuery = true, Type = "Text", ...]
expression SqlDatabase = "PortfolioDB" meta [IsParameterQuery = true, Type = "Text", ...]
```

Each table then starts with the same two lines. This is the real Power Query (M) for `model_scores`:

```
let
    Source = Sql.Database(SqlServer, SqlDatabase),
    scores = Source{[Schema = "p01", Item = "model_scores"]}[Data],
    Typed = Table.TransformColumnTypes(scores, {
        {"client_id", type text}, {"pd_score", type number}, {"risk_decile", Int64.Type}}),
    AddLabel = Table.AddColumn(Typed, "risk_decile_label",
        each "D" & Text.PadStart(Text.From([risk_decile]), 2, "0"), type text),
    Renamed = Table.RenameColumns(AddLabel, {
        {"client_id", "Client ID"}, {"pd_score", "PD Score"}, {"risk_decile", "Risk Decile"},
        {"risk_decile_label", "Risk Decile Label"}, {"model_set", "Model Set"}})
in
    Renamed
```

In plain English: connect, pick the table, set the types, add a label like `D03`, then give the columns friendly names (people read "PD Score", not `pd_score`).

To see it in Desktop: **Home > Transform data**, then click `model_scores` on the left. To change server: **Home > Transform data > Edit parameters**.

The five tables loaded are `fact_loan`, `dim_borrower`, `dim_geography`, `dim_loan_product` and `model_scores`.

---

## 5. The model

### 5.1 Relationships (WHY single direction, one to many)

A filter should flow one way: from a **dimension** (who, what, where) down to the **fact** (the loans). Click "Grade D" in `dim_loan_product` and the loans table filters to grade D loans. Two-way (bidirectional) filters create ambiguous paths and slow, surprising results, so we avoid them.

From `relationships.tmdl`:

```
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
```

"from many to one" is the default in TMDL, so these are all many (fact) to one (dimension), single direction. `model_scores` has one row per client, so it behaves like a dimension too. That is what lets the measure `Avg PD` use `RELATED`.

To see it: click the **Model view** icon on the left bar (third icon). Each line has a `1` on the dimension end and a `*` on the fact end, and a single arrow.

### 5.2 Hidden keys (WHY)

Keys like `Borrower Key` are numbers that only exist to join tables. If they stay visible, someone will drag one into a chart and get a meaningless sum. So every key is set `isHidden`. Also hidden: `Is Default` and `Defaulted Amount` (use the measures `Defaults` and `Defaulted Amount` instead, so everyone gets the same answer).

### 5.3 Sort-by columns (WHY)

Text sorts alphabetically. Income bands would show as `100K-150K, 150K+, 25K-50K, ...` which is nonsense. Each band has a hidden number column, and the band is told to sort by it:

```
column 'LTI Band'
    sortByColumn: 'LTI Band Sort'
```

Same for Loan Amount Band, Interest Rate Band, DTI Band, Age Band, Income Band, Credit History Band, Loan Grade (by `Grade Sort`), Grade Tier, Loan Term and Risk Decile Label.

To do it by hand: **Table view**, click the band column, then **Column tools > Sort by column** and pick the sort column.

---

## 6. The measures table

### WHY a separate table for measures

Measures can live on any table, but then they are scattered. A dedicated `_Measures` table (the underscore puts it at the top of the Data pane) with **display folders** keeps them findable:

| Folder | What is in it |
|---|---|
| 1 Portfolio | Loan Count, Total Loans, Avg Loan Amount, Avg Interest Rate, Avg Loan-to-Income |
| 2 Risk | Defaults, Repaid Loans, Default Rate, Defaulted Amount, Defaulted Amount Share, Portfolio Default Rate, Default Rate Color |
| 3 Model | Avg PD, Predicted Defaults |
| 4 Approval Policy | Approved Loans, Approval Rate, Approved Volume, Defaults of Approved, Default Rate of Approved, Defaults Avoided, Defaults Avoided %, Volume Lost, Good Loans Declined, Defaulted Amount Avoided |
| 5 Data Quality | Clean Rows, Clean Row Share |
| 6 Headlines | Headline Overview, Headline Drivers, Headline Policy, Borrower Title |

Every measure has a **description** (the `///` line above it in TMDL). Hover a measure in the Data pane and the description shows up.

The table itself is one empty row:

```
partition _Measures = calculated
    source = ROW ( "Column", BLANK () )
```

### WHY measures and not columns

A **calculated column** is worked out once per row and stored. A **measure** is worked out at the moment you look at it, for whatever is filtered. A default rate must be "defaults divided by loans **in the current selection**", so it must be a measure. A column could only give you each single loan's 0 or 1.

### 6.1 The basics

```
measure 'Loan Count' = COUNTROWS ( fact_loan )
measure 'Total Loans' = SUM ( fact_loan[Loan Amount] )
measure Defaults = SUM ( fact_loan[Is Default] )
measure 'Default Rate' = DIVIDE ( [Defaults], [Loan Count] )
measure 'Defaulted Amount' = SUM ( fact_loan[Defaulted Amount] )
```

- `COUNTROWS` counts rows of the table, after filters.
- `Is Default` is 1 or 0, so summing it counts defaults.
- **Why `DIVIDE` and not `/`?** If a slicer leaves zero loans, `/` gives an error; `DIVIDE` returns blank. Always use `DIVIDE`.
- Measures are built from other measures (`[Defaults]`, `[Loan Count]`). Fix one, and every measure that uses it is fixed.

```
measure 'Avg Interest Rate' = AVERAGE ( fact_loan[Interest Rate] )
```

The description says "Loans with a missing rate are ignored, not counted as zero." `AVERAGE` skips blanks. Note: Power BI shows the **real** rates here, with blanks skipped. The model in Python used grade medians to fill the 3,116 gaps, but that filled value is a modelling device, not data, so it stays out of the report.

### 6.2 Benchmark and colour

```
measure 'Portfolio Default Rate' = CALCULATE ( [Default Rate], ALLSELECTED () )
measure 'Default Rate Color' = IF ( [Default Rate] > [Portfolio Default Rate], "#C0392B", "#1F6F8B" )
```

**WHY:** a bar is only interesting compared to something. `ALLSELECTED()` removes the filter the bar itself adds (for example "grade D") but keeps the slicers, so each bar is compared to the whole selected portfolio. Bars above it go red, the rest blue.

**CALCULATE in one sentence:** evaluate this measure, but change the filters first.

### 6.3 The model measures

```
measure 'Avg PD' = AVERAGEX ( fact_loan, RELATED ( model_scores[PD Score] ) )
measure 'Predicted Defaults' = SUMX ( fact_loan, RELATED ( model_scores[PD Score] ) )
```

`AVERAGEX` goes through `fact_loan` row by row. For each loan, `RELATED` follows the relationship to the "one" side and fetches that borrower's PD. Then it averages. This works only because `fact_loan` is on the "many" side.

Predicted Defaults is the sum of probabilities: if 100 loans each have a 20% PD, the model expects 20 defaults. Compare it with `Defaults` to see if the model is calibrated.

### 6.4 Data quality

```
measure 'Clean Rows' = CALCULATE ( [Loan Count], fact_loan[DQ Flag] = 0 )
measure 'Clean Row Share' = DIVIDE ( [Clean Rows], [Loan Count] )
```

`DQ Flag` comes from the SQL staging view (`LEARNING_GUIDE.md` section 6.3). 83.0% of rows have no data quality issue.

### 6.5 Dynamic headlines

**WHY:** a title like "Default rate by grade" tells the reader what the chart is. A headline like "Risk jumps 2.8x from grade C to grade D" tells them what it **means**, and it updates when they change a slicer.

```
measure 'Headline Overview' =
    VAR _rate = [Default Rate]
    VAR _c = CALCULATE ( [Default Rate], dim_loan_product[Loan Grade] = "C" )
    VAR _d = CALCULATE ( [Default Rate], dim_loan_product[Loan Grade] = "D" )
    RETURN
        FORMAT ( [Defaults], "#,0" ) & " of " & FORMAT ( [Loan Count], "#,0" ) & " loans defaulted ("
            & FORMAT ( _rate, "0.0%" ) & "). Risk jumps " & FORMAT ( DIVIDE ( _d, _c ), "0.0" )
            & "x from grade C (" & FORMAT ( _c, "0.0%" ) & ") to grade D (" & FORMAT ( _d, "0.0%" ) & ")."
```

- `VAR` stores a value with a name so it is calculated once and the code reads clearly.
- `FORMAT` turns a number into text with a pattern (`"0.0%"`, `"#,0"`).
- `&` joins text.

On the page it reads: *7,108 of 32,581 loans defaulted (21.8%). Risk jumps 2.8x from grade C (20.7%) to grade D (59.0%).*

The headline sits in a **Card (new)** visual or a text box with the measure bound to it, so it is a native visual, not an image.

---

## 7. The what-if parameter: Approval Cut-off

### WHY

The model gives every borrower a PD between 0 and 1. A bank turns that into a decision with a **cut-off**: approve if PD is at or below it. A low cut-off avoids many defaults but turns away good customers too. A high cut-off keeps volume but lets defaults in. There is no single right answer, so we let the user move a slider and see the trade-off.

### HOW it was built

In Desktop this is **Modeling > New parameter > Numeric range** (min 0, max 1, increment 0.01, default 0.5). It creates a table and a measure. Ours, in TMDL:

```
table 'Approval Cut-off'
    measure 'Approval Cut-off Value' = SELECTEDVALUE ( 'Approval Cut-off'[Approval Cut-off], 0.5 )
    column 'Approval Cut-off'  (formatString: 0%)
    partition 'Approval Cut-off' = calculated
        source = SELECTCOLUMNS ( GENERATESERIES ( 0, 100, 1 ), "Value", [Value] / 100 )
```

- `GENERATESERIES(0, 100, 1)` makes the numbers 0 to 100. Divided by 100 gives 0%, 1%, ... 100%.
- `SELECTEDVALUE(column, 0.5)` returns what the slider is on, or 0.5 if nothing (or more than one value) is selected.
- This table has **no relationship** to anything. It only feeds a number into the measures. That is on purpose: we do not want it to filter loans directly.

### The policy measures

```
measure 'Approved Loans' =
    VAR _cut = [Approval Cut-off Value]
    RETURN
        CALCULATE ( [Loan Count], KEEPFILTERS ( model_scores[PD Score] <= _cut ) )

measure 'Approval Rate' = DIVIDE ( [Approved Loans], [Loan Count] )

measure 'Defaults Avoided' =
    VAR _cut = [Approval Cut-off Value]
    RETURN
        CALCULATE ( [Defaults], KEEPFILTERS ( model_scores[PD Score] > _cut ) )

measure 'Volume Lost' =
    VAR _cut = [Approval Cut-off Value]
    RETURN
        CALCULATE ( [Total Loans], KEEPFILTERS ( model_scores[PD Score] > _cut ) )

measure 'Default Rate of Approved' = DIVIDE ( [Defaults of Approved], [Approved Loans] )
```

**Why the `VAR _cut` first?** Inside `CALCULATE` the filter context changes. Reading the slider first, outside, guarantees we use the slider's value.

**Why `KEEPFILTERS`?** Without it, `CALCULATE` would **replace** any existing filter on PD Score. With it, the condition is **added** to what is already there. That matters on the decile chart: in decile D07 we want "D07 loans that are also under the cut-off", not "all loans under the cut-off".

At the default 50% cut-off: approve 84.6% of loans, avoid 3,729 defaults (52% of all defaults), give up 58,977,350 of volume, and the approved book defaults at 12.3% instead of 21.8%.

---

## 8. The pages

All visuals are **native** Power BI visuals (no marketplace visuals). Each main page has the same app-like frame: a navy navigation rail on the left (menu, Reset filters, data note), a slim header with title, subtitle and three synced slicers (Country, Loan grade, Loan intent), and the dynamic headline in a teal bar. Section 8.6 explains how the frame was built.

### 8.1 Executive Overview

| Visual | Type | Fields |
|---|---|---|
| KPI row | Card (new), 6 cards | Loan Count, Total Loans, Default Rate, Defaulted Amount, Avg Interest Rate, Avg PD |
| Default rate by loan grade | Clustered column | X: Loan Grade, Y: Default Rate, colour by `Default Rate Color` |
| Default rate by loan intent | Clustered bar | Y: Loan Intent, X: Default Rate |
| Default rate by home ownership | Clustered bar | Y: Home Ownership, X: Default Rate |

**Click by click: colour bars by a measure.** Select the column chart, open **Format visual > Visual > Columns > Colors**, click **fx**, choose **Format style: Field value**, and pick `Default Rate Color`.

**What it says:** the cliff between grade C (20.7%) and D (59.0%) is the single clearest risk signal in the book. Renters default far more than owners.

### 8.2 Risk Drivers

| Visual | Type | Fields |
|---|---|---|
| Default rate by loan-to-income | Column | LTI Band, Default Rate |
| Prior default on file | Column | Prior Default, Default Rate |
| Default rate by income band | Column | Income Band, Default Rate |
| Key influencers | Key influencers (native AI visual) | Analyze: Loan Outcome. Explain by: grade, LTI band, income band, home ownership, intent, prior default, and others |

**Click by click: Key influencers.**
1. Click the Key influencers icon in **Visualizations**.
2. Drag **fact_loan > Loan Outcome** to **Analyze**.
3. Drag the explanatory fields to **Explain by**.
4. In the visual's dropdown, set "What influences Loan outcome to be" to **Defaulted**.

**WHY it is here:** the bar charts show one factor at a time. Key influencers tests many at once and ranks them, which is a good cross-check of the Python model. Both agree that grade, loan-to-income and home ownership matter most.

**What it says:** loans worth 40%+ of income default at 74.6% vs 11.5% under 10%. A prior default lifts the rate from 18.4% to 37.8%.

### 8.3 Approval Policy

| Visual | Type | Fields |
|---|---|---|
| PD cut-off | Slicer (single value, slider) | Approval Cut-off |
| KPI row | Card (new) | Approval Rate, Default Rate of Approved, Defaults Avoided, Volume Lost, Good Loans Declined |
| Model check by risk decile | Line and clustered column | X: Risk Decile Label. Columns: Default Rate. Line: Avg PD |
| Policy impact by grade | Table | Loan Grade, Loan Count, Approved Loans, Approval Rate, Default Rate, Default Rate of Approved |

**WHY the decile chart:** it is the honest test of the model. Decile 1 is the 10% of borrowers the model thinks are safest. If the model is good, actual default rate climbs steadily from D01 to D10 and the predicted line follows the bars. It does: from about 1% to 84%.

**Click by click: slider slicer.** Add a **Slicer**, drag `Approval Cut-off` into **Field**, then **Format visual > Visual > Slicer settings > Style: Single value**. Drag the slider and watch every card and the headline move.

### 8.4 Borrower Detail (drill-through, hidden)

**WHY:** a manager sees "grade G: 98% default" and asks "who are these people?". Drill-through jumps from any summary to the list of borrowers behind it.

**HOW:** the page has `Loan Grade` (and other fields) in its **Drill through** well. On Approval Policy, right-click a grade row in the table and choose **Drill through > Borrower Detail**. The page shows a dynamic title (`Borrower Title` measure), five KPI cards and a borrower table, and a **Back** button.

### 8.5 TT Segment Risk (tooltip page, hidden)

A small page set to **Page information > Allow use as tooltip**. Hover a bar on the main pages and it shows loan count, default rate, avg PD and defaulted amount for that segment.

### 8.6 The app-like redesign (nav rail, KPI icons, help "?")

Every change below was written into `python/build_report.py`, so the whole look can be rebuilt in one run. Each part is also something you can do by hand in Desktop; the click-by-click steps are under each one.

**Layout grid.** Every main page is 1280 x 720, **Page view: Fit to page**, so there are no scrollbars. The left 200px is the navigation rail; content runs from x = 216 to x = 1264 with a 12px gap between cards. Same grid on every page = it feels like one app, not five slides.

#### 1. Theme (one accent, grey canvas, white rounded cards)

**WHY:** a theme sets the look of every visual at once, so new visuals match automatically.

**HOW:** `StaticResources/RegisteredResources/NovaRisk.json`. One accent (teal `#1F6F8B`), red `#C0392B` only for risk, navy `#0B2545` for text. Its `visualStyles` block gives every visual a light grey border with radius 10 and a white visual header. Each page's canvas is light grey `#F4F6F8`, and every card is white with a soft shadow, so the white cards stand out on the grey canvas.

**Click by click:** **View > Themes > Browse for themes**, pick the JSON. Canvas colour: click an empty part of the page, **Format page > Canvas background > Color**. Card look: select a visual, **Format visual > General > Effects**: Background white, Visual border on with **Rounded corners 10**, Shadow on.

#### 2. Left navigation rail

**WHY:** apps keep the menu in one place on every screen. The highlighted item tells you where you are.

**HOW, piece by piece:**
- **Rail background:** a blank button (no text, no icon, no action) filled navy, 200 x 720. **Insert > Buttons > Blank**, then **Format > Button > Style > Fill**.
- **Logo and app name:** an Image visual with a small SVG shield, and a text box "Nova Risk / Credit risk analytics".
- **Menu:** one native **Button** per main page (**Insert > Buttons > Blank**), 176 x 44, stacked 8px apart. Each button has:
  - **Text** (Executive Overview, Risk Drivers, Approval Policy), left aligned with a **left margin of 40px** to leave room for the icon.
  - **Icon > Icon type: Custom > Browse** and pick a white line-drawing SVG (home, magnifier, sliders). **Image fit: Fit**, **Horizontal alignment: Left**, **Padding 12px**. The icon is part of the button, so clicking anywhere on it works.
  - **Action > Type: Page navigation**, Destination = its page, plus a tooltip "Go to ...".
  - **States:** at the top of **Style**, **Apply settings to** switches between **Default**, **On hover** and **On press**. Default fill is navy, hover a lighter navy, press a darker navy, each with its own text colour.
  - **Selected look:** each page has its own copy of the three buttons. On the page you are on, that page's button is drawn teal with bold white text, so it reads as selected. (A button has no "current page" state of its own; drawing it per page is the native way.)
  - Gotcha: text, fill and icon settings are kept **per state**. Set the icon and the 40px margin in all three states, or the icon disappears on hover.
- **Why buttons and not the Page navigator:** the navigator gives every item the same icon (or none). The first version laid separate image icons over the navigator, which worked but meant two visuals per item. One button per page keeps text, icon, action and states in one visual.
- **Reset filters:** a button with **Action > Type: Clear all slicers** and a custom circular-arrow SVG icon. It clears the slicers on every page with one click, which is simpler and safer than a bookmark (a bookmark would also store page and visual state you did not mean to save).
- **Footer:** a text box with the data source, model AUC and the tip "hover the ? on any visual".

#### 3. Slim header and filter bar

Each main page has the same header: page title and one-line subtitle on the left, the three dropdown slicers (Country, Loan grade, Loan intent) on the right, then the dynamic headline in a teal bar. The slicers are synced (**View > Sync slicers**), so a choice follows you across pages.

#### 4. KPI icons that change colour with the data

**WHY:** an icon lets the eye find the right number without reading every label, and its colour says at a glance whether the number is good, worth watching or bad.

**HOW, in three layers:**

1. **Status measures** (model, `_Measures` > display folder **7 Icons**). Each returns 1 (good), 2 (watch) or 3 (bad). Example:

```DAX
Status Default Rate =
VAR _v = [Default Rate]
VAR _b = [Book Default Rate]      -- whole book, CALCULATE ( [Default Rate], REMOVEFILTERS () ) = 21.82%
RETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v > _b + 0.01, 3, _v < _b - 0.01, 1, 2 )
```

2. **Colour measures** turn the status into a hex colour (`Status Color Default Rate`: green `#2E7D32`, amber `#B26A00`, red `#C0392B`). The card's value uses it: **Format > Callout value > Color > fx > Format style: Field value**.

3. **Icon measures** build a small SVG picture as text, with the colour inside it:

```DAX
Icon Default Rate =
VAR _s  = [Status Default Rate]
VAR _fg = SWITCH ( _s, 1, "%232E7D32", 2, "%23B26A00", 3, "%23C0392B", "%230B2545" )
VAR _bg = SWITCH ( _s, 1, "%23E8F5E9", 2, "%23FFF3E0", 3, "%23FBE9E7", "%23E6EAF0" )
RETURN
"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48' viewBox='0 0 48 48'>"
    & "<circle cx='24' cy='24' r='24' fill='" & _bg & "'/>"
    & "<g fill='none' stroke='" & _fg & "' stroke-width='2.4'> ...triangle drawing... </g></svg>"
```

Three rules make the SVG work: the measure's **Data category = Image URL** (**Measure tools > Data category**), `#` is written as `%23` (a raw `#` ends a URL), and the SVG uses single quotes inside so the DAX string can use double quotes.

The picture is shown by the native **Image** visual in the card's corner: **Format > Image > Style > Image > Image source: Select from data**, then **+Add data** and pick the icon measure. In PBIR that is `"image": { "sourceType": "imageData", "sourceField": <measure> }`.

**Thresholds used** (documented in each measure's description and in each card's "?" text):

| KPI | Green (good) | Amber (watch) | Red (bad) | Benchmark |
|---|---|---|---|---|
| Default rate | > 1 pt below book | within 1 pt | > 1 pt above book | whole book 21.82% |
| Avg predicted PD | > 1 pt below book | within 1 pt | > 1 pt above book | whole book default rate |
| Defaulted amount | share of money lent that defaulted > 1 pt below book | within 1 pt | > 1 pt above | whole book share |
| Approved default % | at least 5 pts below book | lower, by less than 5 pts | not lower | whole book 21.82% |
| Approval rate | 80%+ | 60% to 80% | under 60% | business appetite (assumption) |
| Defaults avoided | 50%+ of all defaults | 25% to 50% | under 25% | share of all defaults |
| Volume lost | up to 10% of money lent | 10% to 25% | over 25% | share of total lent |
| Good loans declined | up to 5% of repaid loans | 5% to 15% | over 15% | share of repaid loans |

Counts and amounts with no good or bad (Loans, Loan amount, Avg interest rate, Avg loan amount, Avg loan-to-income) use a fixed navy icon measure, so every KPI icon comes from the same place.

**What you will see:** with nothing selected, Default rate, Defaulted amount and Avg PD are amber, because the selection IS the book. Pick loan grade A and they turn green; pick grade D and they turn red. On Approval Policy at the 50% cut-off, Approval rate, Approved default % and Defaults avoided are green; Volume lost (18.9%) and Good loans declined (just over 5%) are amber.

**How the measures were added:** Desktop owns the model files, so `python/add_icon_measures.py` inserted the 32 measures straight into `_Measures.tmdl` (Desktop closed), and Desktop picked them up on the next open. Do not run it twice: it stops if the measures are already there.

#### 4b. KPI card layout: name on top, icon top-right

**Problem:** the KPI name sat under the number as the card's category label. On Borrower Detail the cards were 80px tall, so the name was cut in half at the bottom edge.

**Fix (all pages):** the KPI name is now the card's own **title**, top-left, 10pt Segoe UI Semibold dark grey (`#4B5563`), no wrap. The category label under the number is off. The status icon moved to the top-right corner. Every KPI card is 84px tall, so name, icon and number always fit. On Approval Policy the cards are narrower, so their names are 9pt and two were shortened ("Approved default", "Good declined"); the "?" text still gives the full meaning.

**Click by click:** select the card, **Format visual > General > Title: On**, type the name, **Horizontal alignment: Left**, **Text wrap: Off**. Then **Visual > Category label: Off**.

**Number formats:** cards keep **Display units: Auto** (33K, 312M). Two gotchas found while testing:
- Setting **Display units: None** made Desktop show 32,581 as "32.581" on these cards, which reads like a decimal. So counts stay on Auto (33K).
- Auto showed Avg loan amount (9,589) as "9.589". It is now forced to **Thousands** with **1 decimal**, so it reads "9.6K".
- **Currency:** the source Data Dictionary sheet states `loan_amnt`, `person_income` and `other_debt` are in **USD** (even for UK and Canada borrowers). So every money measure and column uses the format string `$#,0;($#,0);$#,0` (Model view > select the measure > Properties > Format > Currency). The cards then show $312M, $77M, $9.6K, and the table shows $4,200. The income-band chart title says "(USD per year)".

#### 4c. UX review fixes (senior BI checklist)

Small, low-risk fixes from a design review:
- **Colour key on every red/blue chart:** a grey 9pt subtitle "Red = above the selected average, blue = below". Before, a reader had to guess what red meant (Format > General > Title > Subtitle).
- **Data labels at the bar end** (Data labels > Position: Outside end), so dark text never sits on a red bar (contrast was too low inside the bar).
- **Decile combo chart:** labels only on the columns, not on the line, so the two sets of numbers no longer overlap (Data labels > Apply settings to: Average predicted PD > Off).
- **Slicer headers** 9pt and darker grey, readable at a glance.

#### 5. Help "?" on every visual

**WHY:** a viewer who has never seen the report can learn what each number means without asking you.

**HOW:** every data visual has its **visual header tooltip** set. Hover the visual and a "?" appears in its header; hover the "?" and 1 to 3 plain sentences explain what it shows and how to read it.

**Click by click:** select the visual, **Format visual > General > Header icons > Icons > Help tooltip: On**. Then **Header icons > Help tooltip** (Tooltip section), **Type: Text**, and type the text.

In the PBIR JSON it is two objects inside `visualContainerObjects`:

```json
"visualHeader":        [{ "properties": { "show": true, "showTooltipButton": true } }],
"visualHeaderTooltip": [{ "properties": { "text": "Loan grade is the bank's own risk rating..." } }]
```

Gotcha: an earlier version also wrote a `titleText` property. Desktop refused to open the report ("Your report has issues that could not be resolved", 36 issues) because that property does not exist in the schema. Removing it fixed every issue. When Desktop lists issues, **Copy details to clipboard** names the exact file and property.

Auto subtitles: the newer chart visuals add an automatic subtitle such as "Default rate, Loans and Selected portfolio rate by Loan Grade". It repeated the title, so it is switched off (**Format > General > Title > Subtitle: Off**).

#### 6. Approval Cut-off slider opens at 50%

**Problem:** the slider opened at 0% while every number on the page used 50% (the measure's default `SELECTEDVALUE(..., 0.5)`), which looked wrong.

**Fix:** a single-value slicer stores its saved position in two places, and both are needed:
- `objects.data.numericStart = 0.5` (where the slider handle sits), and
- `objects.general.filter` = a filter `'Approval Cut-off'[Approval Cut-off] = 0.5` (the value actually selected).

**Click by click:** type `50%` in the slider's box, press Enter, save. The report now opens at 50%, and **Reset filters** brings it back to "nothing selected", where the measures still use 50%.

#### 7. Tables that fit without a horizontal scrollbar

The policy table and the borrower table use 8pt text and short column names (Approved %, Default %, Default % approved) so all columns fit the card width. A vertical scrollbar on the borrower table is expected: it lists every borrower.

#### Rebuilding

Close Power BI Desktop, then from the repo folder:

```
.venv\Scripts\python projects\01-banking-fintech\p01-credit-risk\python\build_report.py
```

The script rewrites every page, so any change you made by hand in Desktop is lost. A copy of the report before this redesign is in `powerbi_backups\`.

---

### 8.7 Backlog round: phone layout, KPI context, toggles, Key Influencers page, country

The report now has 4 menu pages: Executive Overview, Risk Drivers, **Key Influencers** (new) and Approval Policy. Borrower Detail and the tooltip page stay hidden. The model changes are in `python/add_backlog_model.py`, and the report changes are in `build_report.py`. Both are native only.

**1. KPI tiles with a comparison line.** Every KPI is now 4 native visuals stacked in one 116px tile:
- a blank button as the white rounded tile, with a shadow;
- a card with the KPI name as its title and the value (no background of its own);
- the status icon at the top-right;
- a button whose text comes from a measure, such as `Ctx Default Rate` = "+2.1 pts vs book 21.8%".

The comparison line uses the same green, amber or red as the value. Comparisons are against the **whole book** (`REMOVEFILTERS()`), for example "Same as book (21.8%)", "24.7% of money lent", "Actual rate: 21.8%" (under Avg predicted PD) or "5.0% of repaid loans". *Why the card is shorter than the tile:* a card puts its value low down. When the card filled the whole tile, the bottom of the number was cut off. The context line sits in the space below the card.

**2. Phone layout (View > Mobile layout).** Each main page has a phone version:
- title and headline;
- two slicers;
- KPI tiles two per row;
- each chart full width;
- the menu as full-width buttons on a navy panel at the bottom, plus Reset filters.

In PBIR this is a `mobile.json` next to each `visual.json`, holding the phone position (the canvas is 320 wide). The phone draws text bigger, so the KPI names get an 8pt font on the phone only (`visualContainerObjects` inside `mobile.json`). That is the "Customize for mobile" pane in Desktop.

**3. Key Influencers on its own page.** The visual now fills the whole content area (1048 x 576) instead of a strip, and tests 12 fields, now including debt-to-income and country. The headline measure `Headline Influencers` gives the numbers (grades D to G vs A to C, renters vs mortgage). The menu has a new item with a spark icon.

**4. Rate / Loans / Amount toggle.** This sits on the grade chart. It is a normal slicer on a tiny disconnected table `Chart Metric` (Rate, Loans, Amount), shown as horizontal tiles with single select. The selected tile turns dark, so the choice is clear.
- The chart's value is `Grade Metric Value` = `SWITCH(SELECTEDVALUE('Chart Metric'[Chart Metric], "Rate"), "Loans", [Loan Count], "Amount", [Total Loans], [Default Rate])`.
- It has a **dynamic format string**: Model view > measure > Format: Dynamic. That is `formatStringDefinition` in TMDL, and it must be the measure's last property.
- The chart title also comes from a measure (`Grade Chart Title`). The bar colour always shows risk.

Why not bookmarks? A slicer needs no bookmark to maintain, it survives Reset filters, and it works on the phone.

**5. Approval Policy, the empty space.** Under the grade table there are now three tiles headed "What changes at this cut-off":
- Money still lent ($253M, 81%);
- Defaulted $ avoided ($45M, 58% of defaulted money);
- Defaults still approved (3,379, a rate of 12.3%).

They all move with the slider. The grade table is taller, so all 7 grades and the total show without a scrollbar.

**6. Risk Drivers has 8 small charts** in 2 rows of 4: loan-to-income, debt-to-income, prior default, income band, employment type, credit history, loan term and **country**. The country chart title is a measure that states the gap honestly: "By country: only a 0.1 pt gap, country barely matters".

See `docs/brief_coverage.md` for every brief question, the visual that answers it and the number.

## 9. Checking the numbers: DAX vs SQL

### WHY

A dashboard that shows wrong numbers is worse than no dashboard. We check the measures against SQL, and SQL was already checked against the original Excel file by `python\validate_totals.py`.

### HOW

In Desktop: **DAX query view** (fourth icon on the left bar), paste and run:

```
EVALUATE
ROW (
    "Loans", [Loan Count],
    "Default Rate", [Default Rate],
    "Total Loans", [Total Loans],
    "Defaults", [Defaults],
    "Defaulted Amount", [Defaulted Amount],
    "Scores", COUNTROWS ( model_scores )
)
```

In SSMS:

```sql
SELECT COUNT(*) AS loans,
       SUM(CAST(is_default AS INT)) AS defaults,
       AVG(CAST(is_default AS DECIMAL(9,6))) AS default_rate,
       SUM(loan_amount) AS total_loans,
       SUM(defaulted_amount) AS defaulted_amount
FROM p01.fact_loan;

SELECT COUNT(*) FROM p01.model_scores;
```

Result (run on 13 Dec 2026):

| Check | DAX | SQL target | Result |
|---|---|---|---|
| Rows | 32,581 | 32,581 | PASS |
| Default rate | 21.82% | 21.82% | PASS |
| Total loans | 312,431,300 | 312,431,300 | PASS |
| Defaults | 7,108 | 7,108 | PASS |
| Defaulted amount | 77,125,375 | 77,125,375 | PASS |
| model_scores rows | 32,581 | 32,581 | PASS |
| Avg PD | 21.87% | 21.87% (Python) | PASS |

---

## 10. Troubleshooting

### "ReportDefinition: Required artifact is missing in ...definition.pbir"

**What it means:** Desktop read `definition.pbir`, which says "this is a PBIR report", then looked in the `definition\` folder for the files that must be there (`version.json`, `report.json`, `pages\pages.json`, and a `page.json` for every page listed) and did not find one of them, or found one it could not read.

**When it happens:** usually when the report folder is opened while it is still being written, or after files were deleted or renamed by hand.

**Fix:**
1. Close Desktop without saving.
2. Check that `definition\version.json`, `definition\report.json` and `definition\pages\pages.json` exist, and that every name in `pageOrder` in `pages.json` has a matching folder with a `page.json`.
3. If something is missing and you have not designed anything in Desktop yet, re-run `python\build_report.py` to write the files again. If you have, restore the missing file from Git.
4. Open the `.pbip` again.

For p01 this was resolved: the project now opens in Desktop with all five pages, and Desktop saved it cleanly at 19:58 on 13 Dec 2026.

### Visuals show "Can't display the visual" after opening

Data is not loaded yet. Click **Home > Refresh**. If refresh fails, start SQL Server and check **Transform data > Edit parameters**.

### A band shows in the wrong order

Check the band column's **Sort by column** (section 5.3).

### A measure returns blank

Most likely `DIVIDE` by zero because the slicers left no loans. Clear filters with the **Reset filters** button.

---

## 11. Exercises

Try each one before reading the answer.

**1.** Write a measure for the average loan amount of defaulted loans only.

**2.** Why does `Approved Loans` use `KEEPFILTERS`? What would happen on the decile chart without it?

**3.** Write a measure `Model Gap` that shows predicted defaults minus actual defaults. If it is positive in a segment, what does that tell you?

**4.** The Approval Cut-off table has no relationship to any other table. Why is that correct?

**5.** Change the headline on Risk Drivers so it also says the default rate for renters. Which table and column do you filter?

**6.** Someone puts `Interest Rate` straight into a card and sees a huge number. What happened and what is the fix?

**7.** At what cut-off does the approved book's default rate drop below 10%? (Use the slider.)

### Answers

**1.**
```
measure 'Avg Defaulted Loan' = DIVIDE ( [Defaulted Amount], [Defaults] )
```
`Defaulted Amount` is already only the defaulted loans, so divide it by the count of defaults.

**2.** `KEEPFILTERS` adds the PD condition on top of filters already on PD Score. The decile column already filters PD Score to a range (each decile is a PD range). Without `KEEPFILTERS`, `CALCULATE` would replace that filter, and every decile would show the same number: all approved loans in the whole book.

**3.**
```
measure 'Model Gap' = [Predicted Defaults] - [Defaults]
```
Positive means the model expected more defaults than actually happened: it is too pessimistic for that segment (it would decline people who would have repaid).

**4.** The parameter is an input, not a filter on the data. If it were related to loans, moving the slider would filter the loans table itself. We only want the selected number to be read by the measures, which then decide which loans pass.

**5.** Add a variable:
```
VAR _rent = CALCULATE ( [Default Rate], dim_borrower[Home Ownership] = "Rent" )
```
and append `& " Renters default at " & FORMAT ( _rent, "0.0%" ) & "."` to the RETURN text.

**6.** Power BI summed the column (implicit measure): adding up 32,581 interest rates. Use the explicit measure `Avg Interest Rate` instead. To stop it happening, set the column's **Summarization** to **Don't summarize** (Column tools).

**7.** Move the slider down from 50% and watch the "Default rate of approved" card. Write down the first cut-off where it shows under 10%, and the approval rate you pay for it. This is the kind of number a credit committee asks for.

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **AUC** | Area under the ROC curve. How well a model ranks bad loans above good ones. 0.5 is a coin flip, 1.0 is perfect. Ours is 0.874. |
| **Calculated column** | A column worked out once per row when data loads, and stored. |
| **CALCULATE** | DAX function: evaluate an expression after changing the filters. |
| **Cut-off** | The highest PD the bank will approve. |
| **Decile** | One of ten equal-sized groups, here ranked by PD (D01 safest, D10 riskiest). |
| **Dimension table** | Describes things (borrower, product, place). The "one" side of a relationship. |
| **DirectQuery** | Storage mode where Power BI queries the source every time. Not used here. |
| **Display folder** | A folder in the Data pane that groups measures. |
| **Drill-through** | Right-click a data point to jump to a detail page filtered to it. |
| **Fact table** | One row per event (here, per loan) with the numbers to add up. The "many" side. |
| **Filter context** | The set of filters active when a measure is calculated (slicers, the visual's own categories). |
| **Import mode** | Data is copied into the model. Fast, full DAX. Used here. |
| **KEEPFILTERS** | Adds a filter to existing ones instead of replacing them. |
| **Key influencers** | Native AI visual that ranks which fields go with an outcome. |
| **Measure** | A formula calculated on the fly for whatever is filtered. |
| **PBIP** | Power BI Project: a report saved as a folder of text files. |
| **PBIR** | The report part of a PBIP, in JSON, one file per page and visual. |
| **PD** | Probability of default: the model's chance (0 to 1) that a loan goes bad. |
| **RELATED** | Fetches a value from the "one" side of a relationship, row by row. |
| **SELECTEDVALUE** | Returns the single selected value in a column, or a default. |
| **Sort by column** | Makes a text column sort by a hidden number column. |
| **Star schema** | One fact table in the middle, dimension tables around it. |
| **TMDL** | Tabular Model Definition Language: the model saved as readable text. |
| **VAR / RETURN** | Name a value in DAX, then use it in the result. |
| **What-if parameter** | A generated table plus measure that feeds a slider value into DAX. |
