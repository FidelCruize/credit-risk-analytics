"""Insert status + SVG icon measures into _Measures.tmdl (Desktop owns the model, so edit TMDL in place)."""
from pathlib import Path
import sys, uuid
T = Path(sys.argv[1])
s = T.read_text(encoding="utf-8")
assert "Icon Default Rate" not in s, "already added"

GREEN, AMBER, RED, NAVY, TEAL = "#2E7D32", "#B26A00", "#C0392B", "#0B2545", "#1F6F8B"
TINT = {GREEN: "#E8F5E9", AMBER: "#FFF3E0", RED: "#FBE9E7", NAVY: "#E6EAF0", TEAL: "#E3EFF3"}
P = {
 "loans": "<rect x='16' y='12' width='16' height='24' rx='2'/><line x1='20' y1='19' x2='28' y2='19'/><line x1='20' y1='24' x2='28' y2='24'/><line x1='20' y1='29' x2='25' y2='29'/>",
 "money": "<rect x='10' y='16' width='28' height='16' rx='3'/><circle cx='24' cy='24' r='4'/>",
 "warning": "<path d='M24 12 L37 35 H11 Z'/><line x1='24' y1='20' x2='24' y2='27'/><line x1='24' y1='31' x2='24' y2='31.5'/>",
 "trenddown": "<polyline points='10,16 20,26 26,20 38,32'/><polyline points='31,32 38,32 38,25'/>",
 "percent": "<line x1='15' y1='33' x2='33' y2='15'/><circle cx='17' cy='17' r='3'/><circle cx='31' cy='31' r='3'/>",
 "gauge": "<path d='M12 31 A12 12 0 0 1 36 31'/><line x1='24' y1='31' x2='31' y2='22'/><circle cx='24' cy='31' r='1.5'/>",
 "check": "<circle cx='24' cy='24' r='12'/><polyline points='18,24 22,28 30,20'/>",
 "shield": "<path d='M24 11 L35 15 V23 C35 30 30 35 24 37 C18 35 13 30 13 23 V15 Z'/><polyline points='19,24 23,28 29,20'/>",
 "userx": "<circle cx='20' cy='18' r='5'/><path d='M11 35 C11 29 15 26 20 26 C25 26 29 29 29 35'/><line x1='31' y1='16' x2='37' y2='22'/><line x1='37' y1='16' x2='31' y2='22'/>",
 "users": "<circle cx='19' cy='18' r='5'/><path d='M10 35 C10 29 14 26 19 26 C24 26 28 29 28 35'/><circle cx='31' cy='19' r='4'/><path d='M30 26 C35 26 38 29 38 34'/>",
 "ratio": "<line x1='14' y1='24' x2='34' y2='24'/><circle cx='24' cy='16' r='2.5'/><circle cx='24' cy='32' r='2.5'/>",
}

def enc(c): return c.replace("#", "%23")

def svg_dax(glyph, fg_expr, bg_expr):
    head = ("\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48' viewBox='0 0 48 48'>"
            "<circle cx='24' cy='24' r='24' fill='\" & ")
    return (head + bg_expr + " & \"'/><g fill='none' stroke='\" & " + fg_expr +
            " & \"' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'>" + P[glyph] + "</g></svg>\"")

blocks = []
def m(name, folder, desc, dax, fmt=None, cat=None):
    lines = [f"\t/// {desc}", f"\tmeasure '{name}' ="]
    for l in dax.strip("\n").split("\n"):
        lines.append("\t\t\t" + l)
    if fmt: lines.append(f"\t\tformatString: {fmt}")
    lines.append(f"\t\tdisplayFolder: {folder}")
    if cat: lines.append(f"\t\tdataCategory: {cat}")
    lines.append(f"\t\tlineageTag: {uuid.uuid4()}")
    blocks.append("\n".join(lines) + "\n")

F = "7 Icons"
m("Book Default Rate", "2 Risk", "Default rate of the whole book (all 32,581 loans), ignoring every filter. The benchmark for the status icons.",
  "CALCULATE ( [Default Rate], REMOVEFILTERS () )", "0.00%")
m("Book Defaulted Amount Share", "2 Risk", "Defaulted amount / total lent for the whole book, ignoring every filter.",
  "CALCULATE ( [Defaulted Amount Share], REMOVEFILTERS () )", "0.00%")

# status: 1 good (green), 2 watch (amber), 3 bad (red)
STATUS = {
 "Default Rate": ("Within 1 point of the book rate = 2 (watch). More than 1 point above = 3 (bad), more than 1 point below = 1 (good).",
   "VAR _v = [Default Rate]\nVAR _b = [Book Default Rate]\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v > _b + 0.01, 3, _v < _b - 0.01, 1, 2 )"),
 "Avg PD": ("Same rule as Default Rate: predicted PD compared with the book default rate, 1 point either side is watch.",
   "VAR _v = [Avg PD]\nVAR _b = [Book Default Rate]\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v > _b + 0.01, 3, _v < _b - 0.01, 1, 2 )"),
 "Defaulted Amount": ("Share of the money lent that defaulted, compared with the whole book: 1 point either side is watch.",
   "VAR _v = [Defaulted Amount Share]\nVAR _b = [Book Defaulted Amount Share]\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v > _b + 0.01, 3, _v < _b - 0.01, 1, 2 )"),
 "Default Rate of Approved": ("Good when the approved book defaults at least 5 points below the whole book, watch when it is lower but by less, bad when it is not lower.",
   "VAR _v = [Default Rate of Approved]\nVAR _b = [Book Default Rate]\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v <= _b - 0.05, 1, _v < _b, 2, 3 )"),
 "Approval Rate": ("Business appetite: approving 80%+ of applicants is good, 60% to 80% watch, under 60% bad.",
   "VAR _v = [Approval Rate]\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v >= 0.8, 1, _v >= 0.6, 2, 3 )"),
 "Defaults Avoided": ("Share of all defaults the cut-off would avoid: 50%+ good, 25% to 50% watch, under 25% bad.",
   "VAR _v = [Defaults Avoided %]\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v >= 0.5, 1, _v >= 0.25, 2, 3 )"),
 "Volume Lost": ("Share of the money the bank would not lend: up to 10% good, 10% to 25% watch, over 25% bad.",
   "VAR _v = DIVIDE ( [Volume Lost], [Total Loans] )\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v <= 0.1, 1, _v <= 0.25, 2, 3 )"),
 "Good Loans Declined": ("Share of good (repaid) loans the cut-off would turn away: up to 5% good, 5% to 15% watch, over 15% bad.",
   "VAR _v = DIVIDE ( [Good Loans Declined], [Repaid Loans] )\nRETURN SWITCH ( TRUE (), ISBLANK ( _v ), BLANK (), _v <= 0.05, 1, _v <= 0.15, 2, 3 )"),
}
for k, (d, dax) in STATUS.items():
    m(f"Status {k}", F, f"Status of {k}: 1 good, 2 watch, 3 bad. {d}", dax, "0")
    m(f"Status Color {k}", F, f"Colour for {k} (green good, amber watch, red bad). Used for the card value.",
      f'SWITCH ( [Status {k}], 1, "{GREEN}", 2, "{AMBER}", 3, "{RED}", "{NAVY}" )')

ICONS = {  # KPI measure: (glyph, status key or fixed colour)
 "Loan Count": ("loans", NAVY), "Total Loans": ("money", NAVY), "Avg Interest Rate": ("percent", NAVY),
 "Avg Loan Amount": ("money", NAVY), "Avg Loan-to-Income": ("ratio", NAVY), "Borrowers": ("users", NAVY),
 "Default Rate": ("warning", "Default Rate"), "Avg PD": ("gauge", "Avg PD"),
 "Defaulted Amount": ("trenddown", "Defaulted Amount"), "Default Rate of Approved": ("shield", "Default Rate of Approved"),
 "Approval Rate": ("check", "Approval Rate"), "Defaults Avoided": ("shield", "Defaults Avoided"),
 "Volume Lost": ("trenddown", "Volume Lost"), "Good Loans Declined": ("userx", "Good Loans Declined"),
}
for kpi, (g, st) in ICONS.items():
    if st.startswith("#"):
        dax = svg_dax(g, f'"{enc(st)}"', f'"{enc(TINT[st])}"')
        desc = f"Icon for the {kpi} card (fixed navy: a count or amount has no good or bad)."
    else:
        dax = (f"VAR _s = [Status {st}]\n"
               f'VAR _fg = SWITCH ( _s, 1, "{enc(GREEN)}", 2, "{enc(AMBER)}", 3, "{enc(RED)}", "{enc(NAVY)}" )\n'
               f'VAR _bg = SWITCH ( _s, 1, "{enc(TINT[GREEN])}", 2, "{enc(TINT[AMBER])}", 3, "{enc(TINT[RED])}", "{enc(TINT[NAVY])}" )\n'
               "RETURN\n" + svg_dax(g, "_fg", "_bg"))
        desc = f"SVG icon for the {kpi} card. Colour follows [Status {st}]: green good, amber watch, red bad."
    m(f"Icon {kpi}", F, desc, dax, cat="ImageUrl")

anchor = "\tcolumn Column\n"
assert s.count(anchor) == 1
s = s.replace(anchor, "".join(b + "\n" for b in blocks) + anchor)
T.write_text(s, encoding="utf-8", newline="\n")
print(len(blocks), "measures added")
