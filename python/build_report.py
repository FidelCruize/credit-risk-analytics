"""
p01 Credit Risk: writes the Power BI report pages as PBIR JSON (native visuals only).

PBIR stores every page as page.json and every visual as its own visual.json, so a report
can be written as code. This script writes:
    Executive Overview, Risk Drivers, Approval Policy        (main pages)
    Borrower Detail                                           (drill-through, hidden)
    TT Segment Risk                                           (tooltip page, hidden)
plus a custom theme (StaticResources/RegisteredResources/NovaRisk.json).

Usage (repo root):
    .venv\\Scripts\\python projects\\01-banking-fintech\\p01-credit-risk\\python\\build_report.py            all pages
    .venv\\Scripts\\python projects\\01-banking-fintech\\p01-credit-risk\\python\\build_report.py overview   one page

Close Power BI Desktop (or do not save there) before running it: Desktop rewrites these files on save.
Once you start designing in Desktop, Desktop owns the files and this script should not be re-run.
"""
from pathlib import Path
import json
import shutil
import sys

PROJECT = Path(__file__).resolve().parents[1]
PBI = PROJECT / "powerbi"
NAME = "p01_credit_risk"
RPT = PBI / f"{NAME}.Report"
DEF = RPT / "definition"
PAGES = DEF / "pages"

# Theme colours (also in the custom theme file)
NAVY, TEAL, RED, GREY_TXT, BORDER, CANVAS = "#0B2545", "#1F6F8B", "#C0392B", "#404040", "#E1E5EA", "#F4F6F8"
FONT = "'Segoe UI'"

VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"


# ------------------------------------------------------------------ expression helpers
def lit(value):
    return {"expr": {"Literal": {"Value": value}}}


def text(s):
    return lit("'" + s.replace("'", "''") + "'")


def num(n):
    return lit(f"{n}D")


def color(hex_):
    return {"solid": {"color": lit(f"'{hex_}'")}}


def m_expr(prop, entity="_Measures"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def c_expr(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def measure_color(prop):
    return {"solid": {"color": {"expr": m_expr(prop)}}}


def proj(field, display=None, active=None):
    """field = ('m', 'Measure Name') or ('c', 'table', 'Column')."""
    if field[0] == "m":
        f, ref, native = m_expr(field[1]), f"_Measures.{field[1]}", field[1]
    else:
        f, ref, native = c_expr(field[1], field[2]), f"{field[1]}.{field[2]}", field[2]
    p = {"field": f, "queryRef": ref, "nativeQueryRef": native}
    if display:
        p["displayName"] = display
    if active is not None:
        p["active"] = active
    return p


def role(*fields):
    return {"projections": [proj(*f) if isinstance(f, tuple) and isinstance(f[0], tuple) else proj(f)
                            for f in fields]}


def props(**kw):
    return [{"properties": kw}]


# ------------------------------------------------------------------ container helper
def container(name, vtype, x, y, w, h, z, query=None, objects=None, title=None, alt=None,
              background=True, border=True, tooltip_page=None, extra_vco=None, extra=None, help=None,
              subtitle=None):
    vco = {}
    if title:
        vco["title"] = props(show=lit("true"), text=text(title), fontSize=num(11), fontFamily=lit(FONT),
                             bold=lit("true"), fontColor=color(NAVY), titleWrap=lit("true"))
    else:
        vco["title"] = props(show=lit("false"))
    if subtitle:  # a short reading key under the title
        vco["subTitle"] = props(show=lit("true"), text=text(subtitle), fontSize=num(9), fontFamily=lit(FONT),
                                fontColor=color("#6B7280"))
    else:
        vco["subTitle"] = props(show=lit("false"))  # no auto subtitle under the title
    vco["background"] = props(show=lit("true" if background else "false"), color=color("#FFFFFF"),
                              transparency=num(0))
    vco["border"] = props(show=lit("true" if border else "false"), color=color(BORDER), radius=num(10))
    # soft "app card" shadow on every white card
    if background:
        vco["dropShadow"] = props(show=lit("true"), color=color("#0B2545"), transparency=num(88),
                                  position=text("Outer"), preset=text("Custom"), shadowBlur=num(10),
                                  shadowDistance=num(2), shadowSpread=num(0), angle=num(90))
    else:
        vco["dropShadow"] = props(show=lit("false"))
    if help:
        # the native "?" help icon in the visual header; hovering it shows this text
        vco["visualHeader"] = props(show=lit("true"), showTooltipButton=lit("true"))
        vco["visualHeaderTooltip"] = props(
                                           text=text(help), fontSize=num(10), fontFamily=lit(FONT))
    if alt:
        vco["general"] = props(altText=text(alt))
    if tooltip_page:
        vco["visualTooltip"] = props(show=lit("true"), type=lit("'Canvas'"), section=text(tooltip_page))
    if extra_vco:
        vco.update(extra_vco)
    visual = {"visualType": vtype}
    if query:
        visual["query"] = {"queryState": query[0]} if isinstance(query, tuple) else {"queryState": query}
        if isinstance(query, tuple) and query[1]:
            visual["query"]["sortDefinition"] = query[1]
    if objects:
        visual["objects"] = objects
    visual["visualContainerObjects"] = vco
    if extra:
        visual.update(extra.get("visual", {}))
    out = {"$schema": VC_SCHEMA, "name": name,
           "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
           "visual": visual}
    if extra and "root" in extra:
        out.update(extra["root"])
    return out


def sort_by(field, direction="Ascending"):
    f = m_expr(field[1]) if field[0] == "m" else c_expr(field[1], field[2])
    return {"sort": [{"field": f, "direction": direction}]}


# ------------------------------------------------------------------ icons (SVG files, shown with the native Image visual)
# Each icon is a 48x48 SVG: a tinted circle with a simple line drawing on top.
ICON_PATHS = {
    "loans": '<rect x="16" y="12" width="16" height="24" rx="2"/><line x1="20" y1="19" x2="28" y2="19"/>'
             '<line x1="20" y1="24" x2="28" y2="24"/><line x1="20" y1="29" x2="25" y2="29"/>',
    "money": '<rect x="10" y="16" width="28" height="16" rx="3"/><circle cx="24" cy="24" r="4"/>'
             '<line x1="14" y1="20" x2="14" y2="20.5"/><line x1="34" y1="27.5" x2="34" y2="28"/>',
    "warning": '<path d="M24 12 L37 35 H11 Z"/><line x1="24" y1="20" x2="24" y2="27"/>'
               '<line x1="24" y1="31" x2="24" y2="31.5"/>',
    "trenddown": '<polyline points="10,16 20,26 26,20 38,32"/><polyline points="31,32 38,32 38,25"/>',
    "percent": '<line x1="15" y1="33" x2="33" y2="15"/><circle cx="17" cy="17" r="3"/><circle cx="31" cy="31" r="3"/>',
    "gauge": '<path d="M12 31 A12 12 0 0 1 36 31"/><line x1="24" y1="31" x2="31" y2="22"/>'
             '<circle cx="24" cy="31" r="1.5"/>',
    "check": '<circle cx="24" cy="24" r="12"/><polyline points="18,24 22,28 30,20"/>',
    "shield": '<path d="M24 11 L35 15 V23 C35 30 30 35 24 37 C18 35 13 30 13 23 V15 Z"/>'
              '<polyline points="19,24 23,28 29,20"/>',
    "userx": '<circle cx="20" cy="18" r="5"/><path d="M11 35 C11 29 15 26 20 26 C25 26 29 29 29 35"/>'
             '<line x1="31" y1="16" x2="37" y2="22"/><line x1="37" y1="16" x2="31" y2="22"/>',
    "users": '<circle cx="19" cy="18" r="5"/><path d="M10 35 C10 29 14 26 19 26 C24 26 28 29 28 35"/>'
             '<circle cx="31" cy="19" r="4"/><path d="M30 26 C35 26 38 29 38 34"/>',
    "ratio": '<line x1="14" y1="24" x2="34" y2="24"/><circle cx="24" cy="16" r="2.5"/><circle cx="24" cy="32" r="2.5"/>',
    "home": '<path d="M12 23 L24 13 L36 23"/><path d="M16 21 V35 H32 V21"/><rect x="21" y="27" width="6" height="8"/>',
    "search": '<circle cx="21" cy="21" r="8"/><line x1="27" y1="27" x2="35" y2="35"/>',
    "sliders": '<line x1="12" y1="17" x2="36" y2="17"/><line x1="12" y1="31" x2="36" y2="31"/>'
               '<circle cx="19" cy="17" r="3"/><circle cx="30" cy="31" r="3"/>',
    "reset": '<path d="M15 21 A10 10 0 1 1 16 30"/><polyline points="13,13 14,21 22,20"/>',
    "spark": '<path d="M24 9 L27.5 20.5 L39 24 L27.5 27.5 L24 39 L20.5 27.5 L9 24 L20.5 20.5 Z"/>',
    "logo": '<path d="M24 10 L36 14.5 V23 C36 31 31 36 24 38 C17 36 12 31 12 23 V14.5 Z"/>'
            '<polyline points="18,28 22,23 26,26 31,19"/>',
}
TINTS = {TEAL: "#E3EFF3", RED: "#FBE9E7", NAVY: "#E6EAF0"}
ICONS_USED = set()


def icon_file(name, fg, plain=False):
    fname = f"icon_{name}_{fg.strip('#').lower()}{'_plain' if plain else ''}.svg"
    ICONS_USED.add((fname, name, fg, plain))
    return fname


def write_icons():
    folder = RPT / "StaticResources" / "RegisteredResources"
    for old in folder.glob("icon_*.svg"):
        old.unlink()
    for fname, name, fg, plain in sorted(ICONS_USED):
        bg = TINTS.get(fg, "#FFFFFF" if fg != "#FFFFFF" else TEAL)
        if name == "logo":
            bg = TEAL
        circle = "" if plain else f'<circle cx="24" cy="24" r="24" fill="{bg}"/>'
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
               f'{circle}'
               f'<g fill="none" stroke="{fg}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
               f'{ICON_PATHS[name]}</g></svg>')
        (folder / fname).write_text(svg, encoding="utf-8")


def icon(vname, name, fg, x, y, size, z, alt, plain=False, goto=None):
    fname = icon_file(name, fg, plain)
    objects = {
        "general": props(imageUrl={"expr": {"ResourcePackageItem": {
            "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": fname}}}),
        "imageScaling": props(imageScalingType=text("Fit")),
    }
    link = None
    if goto:  # clicking the icon goes to the same page as the menu item under it
        link = {"visualLink": props(show=lit("true"), type=text("PageNavigation"), navigationSection=text(goto))}
    return container(vname, "image", x, y, size, size, z, objects=objects, background=False, border=False,
                     alt=alt, extra_vco=link)


# ------------------------------------------------------------------ layout grid
RAIL_W = 200          # left navigation rail
X0, X1 = 216, 1264    # content area
W = X1 - X0           # 1048
GAP = 12


# ------------------------------------------------------------------ reusable visuals
def textbox(name, x, y, w, h, z, lines, alt):
    """lines = [(text, font, size_pt, colour), ...] one paragraph each."""
    paras = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": f, "fontSize": f"{s}pt", "color": c}}]}
             for t, f, s, c in lines]
    return container(name, "textbox", x, y, w, h, z, background=False, border=False,
                     objects={"general": [{"properties": {"paragraphs": paras}}]}, alt=alt)


def shape_block(name, x, y, w, h, z, fill, alt):
    """A plain coloured block, made from a blank native button (no action)."""
    objects = {"icon": props(show=lit("false")), "text": props(show=lit("false")),
               "fill": [{"properties": {"show": lit("true")}},
                        {"properties": {"fillColor": color(fill), "transparency": num(0)},
                         "selector": {"id": "default"}}],
               "outline": props(show=lit("false"))}
    return container(name, "actionButton", x, y, w, h, z, objects=objects, background=False, border=False,
                     alt=alt, extra_vco={"visualLink": props(show=lit("false"))})


def icon_props(name, padding=12):
    """Button icon = a custom SVG from RegisteredResources (Format > Button > Icon > Icon type: Custom)."""
    fname = icon_file(name, "#FFFFFF", plain=True)
    return {"shapeType": text("custom"),
            "image": {"image": {"name": text(fname),
                                "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                                                         "PackageType": 1, "ItemName": fname}}},
                                "scaling": text("Fit")}},
            "horizontalAlignment": text("left"), "padding": num(padding)}


def nav_button(name, x, y, w, h, z, label, icon_name, page, selected):
    """One menu item: text + custom icon + page navigation, with default, hover and press states."""
    base_fill = TEAL if selected else NAVY
    states = {"default": (base_fill, "#FFFFFF" if selected else "#D6DEE8"),
              "hover": (TEAL if selected else "#16365C", "#FFFFFF"),
              "press": ("#165A72" if selected else "#0E2A4A", "#FFFFFF")}
    text_objs = [{"properties": {"show": lit("true")}}]
    fill_objs = [{"properties": {"show": lit("true")}}]
    icon_objs = [{"properties": {"show": lit("true")}}]
    for st, (fill, fc) in states.items():
        text_objs.append({"properties": {"text": text(label), "fontFamily": lit(FONT), "fontSize": num(10),
                                         "fontColor": color(fc), "bold": lit("true" if selected else "false"),
                                         "horizontalAlignment": text("left"), "leftMargin": lit("40L")},
                          "selector": {"id": st}})
        fill_objs.append({"properties": {"fillColor": color(fill), "transparency": num(0)}, "selector": {"id": st}})
        icon_objs.append({"properties": icon_props(icon_name), "selector": {"id": st}})
    objects = {"text": text_objs, "fill": fill_objs, "icon": icon_objs,
               "outline": [{"properties": {"show": lit("false")}},
                           {"properties": {"roundEdge": num(8)}, "selector": {"id": "default"}}]}
    return container(name, "actionButton", x, y, w, h, z, objects=objects, background=False, border=False,
                     alt=f"Menu button: go to {label}." + (" You are on this page." if selected else ""),
                     extra_vco={"visualLink": props(show=lit("true"), type=text("PageNavigation"),
                                                    navigationSection=text(page),
                                                    tooltip=text(f"Go to {label}"))})


def rail(prefix):
    """Left navigation rail: logo, app name, vertical page menu, reset button, footer."""
    v = [shape_block(f"{prefix}_rail_bg", 0, 0, RAIL_W, 720, 100, NAVY, "Navigation rail background."),
         icon(f"{prefix}_rail_logo", "logo", "#FFFFFF", 18, 20, 40, 110, "Nova Risk logo."),
         textbox(f"{prefix}_rail_name", 62, 14, 136, 56, 120,
                 [("Nova Risk", "Segoe UI Semibold", 15, "#FFFFFF"),
                  ("Credit risk analytics", "Segoe UI", 9, "#A9B8CC")], "App name."),
         textbox(f"{prefix}_rail_menu", 14, 92, 170, 26, 130, [("MENU", "Segoe UI Semibold", 8, "#7F93AD")],
                 "Menu label.")]
    # page menu: one native button per page (custom SVG icon + text + Page navigation action).
    # The button for the page you are on is drawn teal and bold, so it reads as "selected".
    here = {"ov": "p1_executive_overview", "rd": "p2_risk_drivers", "ki": "p5_key_influencers",
            "ap": "p3_approval_policy"}.get(prefix)
    for i, (ic, page, label) in enumerate([("home", "p1_executive_overview", "Executive Overview"),
                                           ("search", "p2_risk_drivers", "Risk Drivers"),
                                           ("spark", "p5_key_influencers", "Key Influencers"),
                                           ("sliders", "p3_approval_policy", "Approval Policy")]):
        v.append(nav_button(f"{prefix}_nav_{i}", 12, 118 + i * 52, 176, 44, 140 + i, label, ic, page, page == here))
    reset_obj = {
        "icon": [{"properties": {"show": lit("true")}},
                 {"properties": icon_props("reset", padding=9), "selector": {"id": "default"}}],
        "text": [{"properties": {"show": lit("true")}},
                 {"properties": {"text": text("Reset filters"), "fontFamily": lit(FONT), "fontSize": num(10),
                                 "fontColor": color("#FFFFFF")}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": lit("true")}},
                    {"properties": {"lineColor": color("#5A7290"), "weight": num(1), "roundEdge": num(8)},
                     "selector": {"id": "default"}}],
        "fill": props(show=lit("false")),
    }
    v.append(container(f"{prefix}_btn_reset", "actionButton", 18, 588, 164, 36, 150, objects=reset_obj,
                       background=False, border=False, alt="Button: clear all slicer selections on every page.",
                       extra_vco={"visualLink": props(show=lit("true"), type=text("ClearAllSlicers"),
                                                      tooltip=text("Clear all slicer selections"))}))
    v.append(textbox(f"{prefix}_rail_foot", 14, 636, 176, 76, 160,
                     [("Data: Onyx Data DataDNA, Sep 2025", "Segoe UI", 8, "#A9B8CC"),
                      ("32,581 loans | PD model AUC 0.874", "Segoe UI", 8, "#A9B8CC"),
                      ("Tip: hover the ? on any visual", "Segoe UI Semibold", 8, "#FFFFFF")],
                     "Data source and help tip."))
    return v


def headline(prefix, measure, size=11):
    objects = {
        "icon": [{"properties": {"show": lit("true"), "shapeType": text("information")}},
                 {"properties": {"lineColor": color("#FFFFFF"), "lineWeight": num(2), "padding": num(6)},
                  "selector": {"id": "default"}}],
        "text": [
            {"properties": {"show": lit("true")}},
            {"properties": {"text": {"expr": m_expr(measure)}, "fontFamily": lit(FONT), "fontSize": num(size),
                            "fontColor": color("#FFFFFF"), "bold": lit("true"),
                            "horizontalAlignment": text("left"), "verticalAlignment": text("middle"),
                            "leftMargin": lit("8L")},
             "selector": {"id": "default"}},
        ],
        "fill": [{"properties": {"show": lit("true")}},
                 {"properties": {"fillColor": color(TEAL), "transparency": num(0)},
                  "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": lit("false")}},
                    {"properties": {"roundEdge": num(10)}, "selector": {"id": "default"}}],
    }
    return container(f"{prefix}_headline", "actionButton", X0, 76, W, 40, 1100, objects=objects,
                     background=False, border=False,
                     alt="Dynamic headline. It states the main finding with numbers and updates with the slicers.",
                     extra_vco={"visualLink": props(show=lit("false"))})


def slicer(prefix, key, entity, column, x, label, w=150):
    objects = {
        "data": props(mode=text("Dropdown")),
        "header": props(show=lit("true"), text=text(label), textSize=num(9), fontFamily=lit(FONT),
                        fontColor=color("#4B5563")),
        "items": props(textSize=num(9), fontFamily=lit(FONT)),
    }
    return container(f"{prefix}_slicer_{key}", "slicer", x, 12, w, 56, 1200 + x,
                     query={"Values": {"projections": [proj(("c", entity, column), active=True)]}},
                     objects=objects,
                     alt=f"Dropdown slicer: filter the report by {label.lower()}. Synced across the three main pages.",
                     help=f"Pick one or more values to filter every visual by {label.lower()}. "
                          "The choice follows you to the other pages. Use Reset filters in the menu to clear it.",
                     extra={"visual": {"syncGroup": {"groupName": key, "fieldChanges": True, "filterChanges": True}}})


def title_box(prefix, title, subtitle):
    return textbox(f"{prefix}_title", X0, 8, 560, 62, 1000,
                   [(title, "Segoe UI Semibold", 20, NAVY), (subtitle, "Segoe UI", 10, "#6B7280")],
                   f"Page title: {title}")


def header(prefix, title, subtitle, headline_measure, headline_size=11):
    return rail(prefix) + [
        title_box(prefix, title, subtitle), headline(prefix, headline_measure, headline_size),
        slicer(prefix, "country", "dim_geography", "Country", 790, "Country"),
        slicer(prefix, "grade", "dim_loan_product", "Loan Grade", 952, "Loan grade"),
        slicer(prefix, "intent", "dim_loan_product", "Loan Intent", 1114, "Loan intent")]


SMALL_AMOUNT = {"Avg Loan Amount"}

# KPIs whose icon and value colour follow the data (measures in the model's "7 Icons" folder)
STATUS_RULE = {
    "Default Rate": "Green = more than 1 point below the whole book (21.82%), amber = within 1 point, red = more than 1 point above.",
    "Avg PD": "Green = more than 1 point below the book default rate (21.82%), amber = within 1 point, red = more than 1 point above.",
    "Defaulted Amount": "Colour compares the share of money lent that defaulted with the whole book: 1 point either side is amber.",
    "Default Rate of Approved": "Green = at least 5 points below the whole book (21.82%), amber = lower but by less, red = not lower.",
    "Approval Rate": "Green = 80% or more approved, amber = 60% to 80%, red = under 60%.",
    "Defaults Avoided": "Green = 50%+ of all defaults avoided, amber = 25% to 50%, red = under 25%.",
    "Volume Lost": "Green = up to 10% of the money lent is lost, amber = 10% to 25%, red = over 25%.",
    "Good Loans Declined": "Green = up to 5% of good (repaid) loans declined, amber = 5% to 15%, red = over 15%.",
}


def kpi_parts(x, y, w, h):
    """Rectangles of the 4 pieces of a KPI tile: white tile, card (name + value), icon, context line."""
    return {"tile": (x, y, w, h), "card": (x, y, w, h - 20), "icon": (x + w - 36, y + 8, 26, 26),
            "ctx": (x, y + h - 24, w, 20)}


def set_mobile(vis, rect):
    vis["_mobile"] = rect
    return vis


def kpi(prefix, i, measure, x, y, w, h, label, help_, icon_name, value_color=NAVY, z=2000, value_size=20,
        icon_measure=None, title_size=10, context=True, mobile=None):
    """KPI tile, all native: a white tile (blank button), a card (name as title + value), an SVG icon drawn by a
    DAX measure, and a context line ("+2.1 pts vs book") from a text measure, coloured like the status."""
    status = measure in STATUS_RULE
    if status:
        help_ = help_ + " " + STATUS_RULE[measure]
    unit_props = {"labelDisplayUnits": lit("1000D"), "labelPrecision": lit("1L")} if measure in SMALL_AMOUNT else {}
    vcolor = measure_color(f"Status Color {measure}") if status else color(value_color)
    objects = {"labels": props(**unit_props, fontSize=num(value_size), fontFamily=lit("'Segoe UI Semibold'"),
                               color=vcolor),
               "categoryLabels": props(show=lit("false"))}
    kpi_title = {"title": props(show=lit("true"), text=text(label), fontSize=num(title_size),
                                fontFamily=lit("'Segoe UI Semibold'"), fontColor=color("#4B5563"),
                                bold=lit("false"), alignment=text("left"), titleWrap=lit("false"))}
    im = icon_measure or f"Icon {measure}"
    icon_obj = {"image": props(sourceType=text("imageData"), sourceField={"expr": m_expr(im)}),
                "imageScaling": props(imageScalingType=text("Fit"))}
    if not context:  # tooltip page: the single-card tile
        card_v = container(f"{prefix}_kpi_{i}", "card", x, y, w, h, z + i,
                           query={"Values": {"projections": [proj(("m", measure), display=label)]}},
                           objects=objects, alt=f"KPI card: {label}. {help_}", help=help_, extra_vco=kpi_title)
        icon_v = container(f"{prefix}_kpi_icon_{i}", "image", x + w - 36, y + 8, 26, 26, z + 50 + i,
                           objects=icon_obj, background=False, border=False, alt=f"Icon for {label}.")
        return [card_v, icon_v]
    P = kpi_parts(x, y, w, h)
    out = []
    tile_obj = {"icon": props(show=lit("false")), "text": props(show=lit("false")),
                "fill": props(show=lit("false")), "outline": props(show=lit("false"))}
    out.append(container(f"{prefix}_kpi_tile_{i}", "actionButton", *P["tile"], z + i, objects=tile_obj,
                         alt=f"Background tile of the {label} KPI.",
                         extra_vco={"visualLink": props(show=lit("false"))}))
    out.append(container(f"{prefix}_kpi_{i}", "card", *P["card"], z + 20 + i,
                         query={"Values": {"projections": [proj(("m", measure), display=label)]}},
                         objects=objects, alt=f"KPI card: {label}. {help_}", help=help_,
                         background=False, border=False, extra_vco=kpi_title))
    out.append(container(f"{prefix}_kpi_icon_{i}", "image", *P["icon"], z + 50 + i, objects=icon_obj,
                         background=False, border=False,
                         alt=f"Icon for {label}" + (", coloured by status." if status else ".")))
    ctx_color = measure_color(f"Status Color {measure}") if status else color("#6B7280")
    ctx_obj = {"icon": props(show=lit("false")),
               "text": [{"properties": {"show": lit("true")}},
                        {"properties": {"text": {"expr": m_expr(f"Ctx {measure}")}, "fontFamily": lit(FONT),
                                        "fontSize": num(8), "fontColor": ctx_color, "bold": lit("false"),
                                        "horizontalAlignment": text("left"), "verticalAlignment": text("middle"),
                                        "leftMargin": lit("10L")}, "selector": {"id": "default"}}],
               "fill": props(show=lit("false")), "outline": props(show=lit("false"))}
    out.append(container(f"{prefix}_kpi_ctx_{i}", "actionButton", *P["ctx"], z + 70 + i, objects=ctx_obj,
                         background=False, border=False, alt=f"Comparison for {label} (vs the whole book).",
                         extra_vco={"visualLink": props(show=lit("false"))}))
    if mobile:
        MP = kpi_parts(*mobile)
        for vis, key in zip(out, ["tile", "card", "icon", "ctx"]):
            set_mobile(vis, MP[key])
        # the phone draws text larger, so the KPI name gets a smaller font there (mobile-only formatting)
        out[1]["_mobile_vco"] = {"title": props(fontSize=num(8))}
    return out


def rate_chart(name, vtype, category, x, y, w, h, z, title, alt, help_, tooltip=True, measure="Default Rate",
               title_measure=None, display="Default rate",
               subtitle="Red = default rate above the selected average, blue = below"):
    """Bar or column chart of a rate by a category, red when above the selected portfolio rate."""
    objects = {
        "dataPoint": [{"properties": {"fill": measure_color("Default Rate Color")},
                       "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}],
        "labels": props(show=lit("true"), fontSize=num(9), fontFamily=lit(FONT), color=color(GREY_TXT),
                        labelPrecision=lit("1L"), labelPosition=text("OutsideEnd")),
        "valueAxis": props(show=lit("false"), gridlineShow=lit("false")),
        "categoryAxis": props(fontSize=num(9), fontFamily=lit(FONT), labelColor=color(GREY_TXT),
                              showAxisTitle=lit("false")),
        "legend": props(show=lit("false")),
    }
    q = ({"Category": {"projections": [proj(category, active=True)]},
          "Y": {"projections": [proj(("m", measure), display=display)]},
          "Tooltips": {"projections": [proj(("m", "Loan Count"), display="Loans"),
                                       proj(("m", "Portfolio Default Rate"), display="Selected portfolio rate")]}},
         sort_by(category, "Ascending"))
    v = container(name, vtype, x, y, w, h, z, query=q, objects=objects, title=title or "x", alt=alt, help=help_,
                  tooltip_page="tt_segment_risk" if tooltip else None, subtitle=subtitle)
    if title_measure:  # title text from a measure (Format > Title > Text > fx)
        v["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"] = {"expr": m_expr(title_measure)}
    return v


RATE_HELP = ("Default rate = defaulted loans / all loans in each group. Red bars are above the default rate of "
             "everything currently selected, blue bars are below it. Hover a bar for loan count and details.")


def toggle(name, table, default, x, y, w, h, z, alt, help_):
    """Segmented toggle buttons: a native slicer in horizontal tile mode, single select, on a small
    disconnected table. A measure reads the choice with SELECTEDVALUE."""
    objects = {
        "data": props(mode=text("Basic")),
        "general": props(orientation=num(1), filter={"filter": {
            "Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": table}}],
                "Values": [[{"Literal": {"Value": f"'{default}'"}}]]}}}]}}),
        "selection": props(singleSelect=lit("true"), strictSingleSelect=lit("true"),
                           selectAllCheckboxEnabled=lit("false")),
        "header": props(show=lit("false")),
        "items": props(textSize=num(9), fontFamily=lit(FONT), fontColor=color(NAVY), background=color("#EEF2F6")),
    }
    return container(name, "slicer", x, y, w, h, z,
                     query={"Values": {"projections": [proj(("c", table, table), active=True)]}},
                     objects=objects, background=False, border=False, alt=alt, help=help_)


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")


MOBILE_SCHEMA = ("https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
                 "visualContainerMobileState/2.3.0/schema.json")


def write_page(page_id, display, visuals, page_extra=None, width=1280, height=720):
    pdir = PAGES / page_id
    if pdir.exists():
        shutil.rmtree(pdir)
    page = {"$schema": PAGE_SCHEMA, "name": page_id, "displayName": display, "displayOption": "FitToPage",
            "height": height, "width": width,
            "objects": {"background": props(color=color(CANVAS), transparency=num(0)),
                        "outspace": props(color=color(CANVAS))}}
    if page_extra:
        page.update(page_extra)
    write_json(pdir / "page.json", page)
    n_mobile = 0
    for v in visuals:
        mob = v.pop("_mobile", None)
        mob_vco = v.pop("_mobile_vco", None)
        write_json(pdir / "visuals" / v["name"] / "visual.json", v)
        if mob:  # phone layout position (View > Mobile layout)
            mx, my, mw, mh = mob
            z = v["position"]["z"]
            mstate = {"$schema": MOBILE_SCHEMA,
                      "position": {"x": mx, "y": my, "z": z, "height": mh, "width": mw, "tabOrder": z}}
            if mob_vco:
                mstate["visualContainerObjects"] = mob_vco
            write_json(pdir / "visuals" / v["name"] / "mobile.json", mstate)
            n_mobile += 1
    print(f"  page written: {display} ({len(visuals)} visuals, {n_mobile} on the phone layout)")


# ------------------------------------------------------------------ phone layout helpers (canvas 320 wide)
MX, MW = 8, 304
MHALF = 148


def by_name(v, name):
    return next(x for x in v if x["name"] == name)


def mobile_top(v, p, with_slicers=True):
    """Phone: title, headline, two slicers. Returns the next free y."""
    set_mobile(by_name(v, f"{p}_title"), (MX, 4, MW, 76))
    set_mobile(by_name(v, f"{p}_headline"), (MX, 84, MW, 100))
    y = 192
    if with_slicers:
        set_mobile(by_name(v, f"{p}_slicer_country"), (MX, y, MHALF, 56))
        set_mobile(by_name(v, f"{p}_slicer_grade"), (MX + MHALF + 8, y, MHALF, 56))
        y += 64
    return y


def mobile_menu(v, p, y):
    """Phone: the page menu and Reset filters as full-width rows on a navy panel at the bottom."""
    set_mobile(by_name(v, f"{p}_rail_bg"), (0, y, 320, 4 * 50 + 40 + 24))
    y += 12
    for i in range(4):
        set_mobile(by_name(v, f"{p}_nav_{i}"), (MX, y, MW, 44))
        y += 50
    set_mobile(by_name(v, f"{p}_btn_reset"), (MX, y, MW, 40))
    return y + 52


def mobile_kpis(n, y0, h=116):
    """Phone rectangles for n KPI tiles, two per row."""
    return [(MX + (i % 2) * (MHALF + 8), y0 + (i // 2) * (h + 8), MHALF, h) for i in range(n)]


# ------------------------------------------------------------------ pages
KH = 116  # KPI tile height (name, value and context line, with headroom)


def page_overview():
    p = "ov"
    v = header(p, "Executive Overview", "Nova Bank personal loans: USA, UK and Canada. 32,581 loans.",
               "Headline Overview")
    y_m = mobile_top(v, p)
    kpis = [("Loan Count", "Loans", "loans", NAVY,
             "Number of loans in the current selection. One row in fact_loan is one loan."),
            ("Total Loans", "Loan amount", "money", NAVY,
             "Total original amount lent for the selected loans (sum of Loan Amount), in US dollars."),
            ("Default Rate", "Default rate", "warning", RED,
             "Share of selected loans that defaulted: Defaults / Loans. The whole book is 21.82%."),
            ("Defaulted Amount", "Defaulted amount", "trenddown", RED,
             "Original amount of the loans that defaulted, in US dollars. It is not the final loss: the data "
             "has no recoveries."),
            ("Avg Interest Rate", "Avg interest rate", "percent", NAVY,
             "Average interest rate of the selected loans. 3,116 loans with no rate are left out, not counted as 0."),
            ("Avg PD", "Avg predicted PD", "gauge", TEAL,
             "Average probability of default predicted by the logistic regression model (0% to 100%). "
             "Close to the actual default rate (shown under it) means the model is well calibrated.")]
    kw = (W - 5 * GAP) // 6
    mk = mobile_kpis(6, y_m)
    for i, (m, lab, ic, col, hlp) in enumerate(kpis):
        v += kpi(p, i, m, X0 + i * (kw + GAP), 128, kw, KH, lab, hlp, ic, col, mobile=mk[i])
    y_m = mk[-1][1] + KH + 12
    y = 128 + KH + GAP
    h = 704 - y
    w1 = 540
    w2 = (W - w1 - 2 * GAP) // 2
    v.append(rate_chart(f"{p}_col_grade", "clusteredColumnChart", ("c", "dim_loan_product", "Loan Grade"),
                        X0, y, w1, h, 3000, None,
                        "Column chart by loan grade A to G. The Rate / Loans / Amount buttons switch the bar "
                        "height; colour always shows default risk. Right-click a bar to drill through.",
                        "Loan grade is the bank's own risk rating, A (best) to G (worst). Use the Rate / Loans / "
                        "Amount buttons to switch what the bar height shows. The colour always shows risk: red "
                        "bars default above the selected average, blue below. Right-click a bar and choose "
                        "Drill through to see the borrowers.",
                        measure="Grade Metric Value", title_measure="Grade Chart Title", display="Selected metric"))
    set_mobile(v[-1], (MX, y_m + 40, MW, 300))
    v.append(toggle(f"{p}_tgl_metric", "Chart Metric", "Rate", X0 + w1 - 252, y + 8, 240, 30, 3050,
                    "Toggle buttons: show the grade chart as default rate, number of loans or amount lent.",
                    "Switch the grade chart between default rate, number of loans and amount lent (USD)."))
    set_mobile(v[-1], (MX, y_m, 240, 34))
    y_m += 352
    v.append(rate_chart(f"{p}_bar_intent", "clusteredBarChart", ("c", "dim_loan_product", "Loan Intent"),
                        X0 + w1 + GAP, y, w2, h, 3100, "Default rate by loan intent",
                        "Bar chart of default rate by loan purpose, red when above the selected portfolio rate.",
                        "Loan intent is what the borrower said the money is for. " + RATE_HELP))
    v[-1]["visual"]["query"]["sortDefinition"] = sort_by(("m", "Default Rate"), "Descending")
    set_mobile(v[-1], (MX, y_m, MW, 280))
    y_m += 292
    v.append(rate_chart(f"{p}_bar_home", "clusteredBarChart", ("c", "dim_borrower", "Home Ownership"),
                        X0 + w1 + w2 + 2 * GAP, y, W - w1 - w2 - 2 * GAP, h, 3200, "Default rate by home ownership",
                        "Bar chart of default rate by home ownership. Other has only 107 loans.",
                        "Whether the borrower rents, has a mortgage, owns outright or other. " + RATE_HELP +
                        " Other is only 107 loans, so treat it with care."))
    v[-1]["visual"]["query"]["sortDefinition"] = sort_by(("m", "Default Rate"), "Descending")
    set_mobile(v[-1], (MX, y_m, MW, 240))
    y_m += 252
    mobile_menu(v, p, y_m)
    write_page("p1_executive_overview", "Executive Overview", v)


def page_drivers():
    p = "rd"
    v = header(p, "Risk Drivers", "What separates borrowers who default from those who repay.",
               "Headline Drivers")
    y_m = mobile_top(v, p)
    cw = (W - 3 * GAP) // 4
    h = (704 - 128 - GAP) // 2
    charts = [
        ("col_lti", "clusteredColumnChart", ("c", "fact_loan", "LTI Band"), "Loan-to-income",
         "Loan-to-income = loan amount / yearly income. A loan worth 40% of a year's pay is much harder to repay "
         "than one worth 10%."),
        ("col_dti", "clusteredColumnChart", ("c", "fact_loan", "DTI Band"), "Debt-to-income",
         "Debt-to-income = all debt / yearly income. Note: the source says other debt is simulated data."),
        ("col_prior", "clusteredColumnChart", ("c", "dim_borrower", "Prior Default"), "Prior default on file",
         "Yes means the credit file already shows an earlier default."),
        ("col_income", "clusteredColumnChart", ("c", "dim_borrower", "Income Band"), "Income band (USD per year)",
         "Borrowers grouped by yearly income in US dollars."),
        ("bar_emp", "clusteredBarChart", ("c", "dim_borrower", "Employment Type"), "Employment type",
         "Full-time, part-time, self-employed or unemployed. The gaps here are small."),
        ("col_hist", "clusteredColumnChart", ("c", "dim_borrower", "Credit History Band"), "Credit history length",
         "Years of credit history on file. Longer history barely changes the rate in this data."),
        ("col_term", "clusteredColumnChart", ("c", "dim_loan_product", "Loan Term"), "Loan term",
         "Length of the loan in months. 12-month loans are a little safer."),
        ("col_country", "clusteredColumnChart", ("c", "dim_geography", "Country"), None,
         "USA, UK and Canada. The title states the gap between the highest and lowest country."),
    ]
    for k, (key, vt, cat, title, hlp) in enumerate(charts):
        x = X0 + (k % 4) * (cw + GAP)
        yy = 128 + (k // 4) * (h + GAP)
        w_ = cw if k % 4 < 3 else W - 3 * (cw + GAP)
        vis = rate_chart(f"{p}_{key}", vt, cat, x, yy, w_, h, 2000 + k * 100, title,
                         f"Chart of default rate by {(title or 'country').lower()}.", hlp + " " + RATE_HELP,
                         title_measure="Country Title" if key == "col_country" else None,
                         subtitle="Red = above the selected average")
        if key == "bar_emp":
            vis["visual"]["query"]["sortDefinition"] = sort_by(("m", "Default Rate"), "Descending")
        v.append(set_mobile(vis, (MX, y_m, MW, 220)))
        y_m += 232
    mobile_menu(v, p, y_m)
    write_page("p2_risk_drivers", "Risk Drivers", v)


def page_influencers():
    p = "ki"
    v = header(p, "Key Influencers", "Power BI's built-in AI ranks what raises the chance of default.",
               "Headline Influencers")
    y_m = mobile_top(v, p)
    ki_fields = [("dim_loan_product", "Loan Grade"), ("fact_loan", "LTI Band"), ("dim_borrower", "Home Ownership"),
                 ("dim_loan_product", "Loan Intent"), ("dim_borrower", "Income Band"),
                 ("dim_borrower", "Prior Default"), ("dim_borrower", "Employment Type"),
                 ("dim_borrower", "Credit History Band"), ("dim_loan_product", "Loan Term"),
                 ("dim_borrower", "Age Band"), ("fact_loan", "DTI Band"), ("dim_geography", "Country")]
    q = {"Target": {"projections": [proj(("c", "fact_loan", "Loan Outcome"), display="Loan outcome")]},
         "ExplainBy": {"projections": [proj(("c", t, c)) for t, c in ki_fields]}}
    ki_obj = {"keyDrivers": props(targetValue=lit("'''Defaulted'''"))}  # analyse "Defaulted" by default
    v.append(container(f"{p}_ki_default", "keyDriversVisual", X0, 128, W, 576, 3000, query=q, objects=ki_obj,
                       title="What makes a loan more likely to default? Click a factor on the left for the detail",
                       alt="Key Influencers visual. Analyses Loan outcome and ranks the factors that most "
                           "increase the chance of Defaulted. Also shows top segments.",
                       help="Power BI's built-in AI tests 12 borrower and loan fields and ranks which ones most "
                            "raise the chance of Defaulted. Click a factor on the left to see the detail on the "
                            "right. The Top segments tab finds the groups with the highest default rate: the "
                            "risky borrower profiles the brief asks about."))
    set_mobile(v[-1], (MX, y_m, MW, 560))
    mobile_menu(v, p, y_m + 572)
    write_page("p5_key_influencers", "Key Influencers", v)


def page_policy():
    p = "ap"
    v = header(p, "Approval Policy", "What if the bank declined every loan above a predicted PD cut-off?",
               "Headline Policy", headline_size=10)
    y_m = mobile_top(v, p, with_slicers=False)
    slicer_obj = {
        "data": props(mode=text("Single"), numericStart=num(0.5)),  # slider opens at 50%
        "header": props(show=lit("true"), text=text("Approve PD up to"), textSize=num(10),
                        fontFamily=lit(FONT), fontColor=color(NAVY), bold=lit("true")),
        "numericInputStyle": props(fontSize=num(14), fontFamily=lit(FONT)),
        "slider": props(show=lit("true"), color=color(TEAL)),
        # saved selection = 50%, so the slider opens at the same value as the measure default
        "general": props(filter={"filter": {
            "Version": 2, "From": [{"Name": "a", "Entity": "Approval Cut-off", "Type": 0}],
            "Where": [{"Condition": {"Comparison": {
                "ComparisonKind": 0,
                "Left": {"Column": {"Expression": {"SourceRef": {"Source": "a"}}, "Property": "Approval Cut-off"}},
                "Right": {"Literal": {"Value": "0.5D"}}}}}]}}),
    }
    sw = 200
    v.append(container(f"{p}_slicer_cutoff", "slicer", X0, 128, sw, KH, 2000,
                       query={"Values": {"projections": [proj(("c", "Approval Cut-off", "Approval Cut-off"),
                                                              active=True)]}},
                       objects=slicer_obj,
                       alt="What-if slider: choose the highest predicted probability of default the bank will approve.",
                       help="Drag to set the highest predicted probability of default (PD) the bank will accept. "
                            "Loans at or below it are approved, the rest declined. Every number on this page "
                            "recalculates. Default is 50%."))
    set_mobile(v[-1], (MX, y_m, MW, 90))
    y_m += 100
    kpis = [("Approval Rate", "Approval rate", "check", NAVY,
             "Share of loans with PD at or below the cut-off, so they would be approved."),
            ("Default Rate of Approved", "Approved default", "shield", RED,
             "Default rate of the approved loans only. Compare it with 21.82% for the whole book."),
            ("Defaults Avoided", "Defaults avoided", "shield", TEAL,
             "Loans that really defaulted and would have been declined by this cut-off."),
            ("Volume Lost", "Volume lost", "trenddown", RED,
             "Loan amount (USD) the bank would not lend: all declined loans, good and bad."),
            ("Good Loans Declined", "Good declined", "userx", RED,
             "Declined loans that actually repaid. This is the cost of being strict.")]
    kx0 = X0 + sw + GAP
    kw = (X1 - kx0 - 4 * GAP) // 5
    mk = mobile_kpis(5, y_m)
    for i, (m, lab, ic, c, hlp) in enumerate(kpis):
        v += kpi(p, i, m, kx0 + i * (kw + GAP), 128, kw, KH, lab, hlp, ic, c, z=2100, value_size=18, title_size=9,
                 mobile=mk[i])
    y_m = mk[-1][1] + KH + 12
    y0 = 128 + KH + GAP
    # decile combo: actual default rate (columns) vs average predicted PD (line)
    q = ({"Category": {"projections": [proj(("c", "model_scores", "Risk Decile Label"), display="Risk decile",
                                            active=True)]},
          "Y": {"projections": [proj(("m", "Default Rate"), display="Actual default rate")]},
          "Y2": {"projections": [proj(("m", "Avg PD"), display="Average predicted PD")]},
          "Tooltips": {"projections": [proj(("m", "Loan Count"), display="Loans"),
                                       proj(("m", "Approved Loans"), display="Approved at cut-off")]}},
         sort_by(("c", "model_scores", "Risk Decile Label")))
    objects = {
        "dataPoint": [{"properties": {"fill": color(TEAL)}, "selector": {"metadata": "_Measures.Default Rate"}},
                      {"properties": {"fill": color(RED)}, "selector": {"metadata": "_Measures.Avg PD"}}],
        "labels": [{"properties": {"show": lit("true"), "fontSize": num(8), "fontFamily": lit(FONT),
                                   "color": color(GREY_TXT), "labelPrecision": lit("0L")}},
                   {"properties": {"show": lit("false")}, "selector": {"metadata": "_Measures.Avg PD"}}],
        "legend": props(show=lit("true"), position=text("Top"), fontSize=num(9)),
        "valueAxis": props(show=lit("true"), gridlineShow=lit("false"), secShow=lit("false"), start=num(0),
                           end=num(1), secStart=num(0), secEnd=num(1)),
        "categoryAxis": props(fontSize=num(9), showAxisTitle=lit("true"), titleText=text("Risk decile (1 = safest)")),
    }
    cw = 460
    combo = container(f"{p}_combo_decile", "lineClusteredColumnComboChart", X0, y0, cw, 704 - y0, 3000,
                      query=q, objects=objects,
                      title="Model check: actual default rate climbs from decile 1 to 10 and tracks predicted PD",
                      alt="Combo chart by model risk decile: columns show the actual default rate, the line "
                          "shows the average predicted probability of default.", tooltip_page="tt_segment_risk",
                      help="Borrowers are ranked by predicted PD and cut into 10 equal groups: D01 is the safest "
                           "10%, D10 the riskiest. Columns are the real default rate, the red line is what the "
                           "model predicted. Rising columns and a line that follows them mean the model works. "
                           "D01 to D03 are the safe borrowers, D09 and D10 the risky ones.")
    v.append(combo)
    # grade table (top right)
    cols = [("c", "dim_loan_product", "Loan Grade"), ("m", "Loan Count"), ("m", "Approved Loans"),
            ("m", "Approval Rate"), ("m", "Default Rate"), ("m", "Default Rate of Approved"),
            ("m", "Defaults Avoided")]
    disp = [None, "Loans", "Approved", "Approved %", "Default %", "Default % approved", "Defaults avoided"]
    q = ({"Values": {"projections": [proj(f, display=d) for f, d in zip(cols, disp)]}},
         sort_by(("c", "dim_loan_product", "Loan Grade")))
    objects = {
        "columnHeaders": props(fontSize=num(8), fontFamily=lit(FONT), fontColor=color("#FFFFFF"),
                               backColor=color(NAVY), wordWrap=lit("true")),
        "values": props(fontSize=num(8), fontFamily=lit(FONT)),
        "total": props(totals=lit("true"), fontSize=num(8)),
        "grid": props(gridHorizontal=lit("true"), rowPadding=num(3)),
    }
    tx, tw, th = X0 + cw + GAP, W - cw - GAP, 276
    table = container(f"{p}_tbl_grade", "tableEx", tx, y0, tw, th, 3100, query=q, objects=objects,
                      title="Policy impact by grade (right-click a grade to drill through)",
                      alt="Table by loan grade: loans, approved loans, approval rate, default rate before and "
                          "after the cut-off, and defaults avoided.",
                      help="One row per loan grade at the chosen cut-off: how many loans, how many approved, the "
                           "default rate before (all loans) and after (approved only), and defaults avoided. "
                           "Right-click a grade and Drill through to list its borrowers.")
    v.append(table)
    # "what changes at this cut-off": 3 money tiles under the table
    ly = y0 + th + GAP
    v.append(textbox(f"{p}_lbl_changes", tx, ly, tw, 24, 3150,
                     [("What changes at this cut-off", "Segoe UI Semibold", 11, NAVY)],
                     "Section label: what changes at the chosen cut-off."))
    ch = [("Approved Volume", "Money still lent", "money", NAVY,
           "Loan amount (USD) the bank still lends: all loans at or below the cut-off.", "Icon Total Loans"),
          ("Defaulted Amount Avoided", "Defaulted $ avoided", "shield", TEAL,
           "Original amount (USD) of the loans that defaulted and that the cut-off would decline.",
           "Icon Defaults Avoided"),
          ("Defaults of Approved", "Defaults still approved", "warning", RED,
           "Loans that pass the cut-off but still default. The cut-off cannot catch every bad loan.",
           "Icon Default Rate of Approved")]
    cw3 = (tw - 2 * GAP) // 3
    mk2 = mobile_kpis(3, y_m + 312 + 230 + 12 + 30)
    for k, (m, lab, ic, c, hlp, icm) in enumerate(ch):
        v += kpi(p, 10 + k, m, tx + k * (cw3 + GAP), ly + 28, cw3, KH, lab, hlp, ic, c, z=3300,
                 value_size=18, title_size=9, icon_measure=icm, mobile=mk2[k])
    set_mobile(combo, (MX, y_m, MW, 300))
    set_mobile(table, (MX, y_m + 312, MW, 230))
    set_mobile(v[-13], (MX, y_m + 312 + 230 + 12, MW, 26))
    mobile_menu(v, p, mk2[-1][1] + KH + 16)
    write_page("p3_approval_policy", "Approval Policy", v)


def page_detail():
    p = "bd"
    v = rail(p)
    v.append(container(f"{p}_title", "actionButton", X0, 12, 900, 48, 1000, background=False, border=False,
                       objects={"icon": props(show=lit("false")),
                                "text": [{"properties": {"show": lit("true")}},
                                         {"properties": {"text": {"expr": m_expr("Borrower Title")},
                                                         "fontFamily": lit("'Segoe UI Semibold'"), "fontSize": num(16),
                                                         "fontColor": color(NAVY), "horizontalAlignment": text("left")},
                                          "selector": {"id": "default"}}],
                                "fill": props(show=lit("false")), "outline": props(show=lit("false"))},
                       alt="Dynamic title: how many borrowers are in the drilled selection and their average PD.",
                       extra_vco={"visualLink": props(show=lit("false"))}))
    set_mobile(v[-1], (MX, 4, 220, 72))
    back_obj = {"icon": [{"properties": {"shapeType": text("back"), "show": lit("true")}},
                         {"properties": {"lineColor": color("#FFFFFF")}, "selector": {"id": "default"}}],
                "text": [{"properties": {"show": lit("true")}},
                         {"properties": {"text": text("Back"), "fontSize": num(10), "fontColor": color("#FFFFFF")},
                          "selector": {"id": "default"}}],
                "fill": [{"properties": {"show": lit("true")}},
                         {"properties": {"fillColor": color(TEAL), "transparency": num(0)},
                          "selector": {"id": "default"}}],
                "outline": [{"properties": {"show": lit("false")}},
                            {"properties": {"roundEdge": num(8)}, "selector": {"id": "default"}}]}
    v.append(container(f"{p}_btn_back", "actionButton", X1 - 110, 18, 110, 36, 1100, background=False, border=False,
                       objects=back_obj, alt="Back button: return to the page you drilled from.",
                       extra_vco={"visualLink": props(show=lit("true"), type=text("Back"),
                                                      tooltip=text("Back to the previous page"))}))
    set_mobile(v[-1], (232, 20, 80, 36))
    kpis = [("Loan Count", "Borrowers", "users", NAVY, "Number of borrowers in the drilled selection."),
            ("Default Rate", "Default rate", "warning", RED, "Share of these borrowers whose loan defaulted."),
            ("Avg PD", "Avg predicted PD", "gauge", TEAL, "Average model probability of default for these borrowers."),
            ("Avg Loan Amount", "Avg loan amount", "money", NAVY, "Average original loan amount, in US dollars."),
            ("Avg Loan-to-Income", "Avg loan-to-income", "ratio", NAVY,
             "Average loan amount divided by yearly income.")]
    kw = (W - 4 * GAP) // 5
    mk = mobile_kpis(5, 84)
    for i, (m, lab, ic, c, hlp) in enumerate(kpis):
        v += kpi(p, i, m, X0 + i * (kw + GAP), 72, kw, KH, lab, hlp, ic, c, z=1200,
                 icon_measure="Icon Borrowers" if m == "Loan Count" else None, mobile=mk[i])
    y_m = mk[-1][1] + KH + 12
    cols = [("c", "dim_borrower", "Client ID"), ("c", "dim_loan_product", "Loan Grade"),
            ("c", "dim_loan_product", "Loan Intent"), ("c", "dim_borrower", "Age"),
            ("c", "dim_borrower", "Home Ownership"), ("c", "dim_borrower", "Employment Type"),
            ("c", "dim_borrower", "Prior Default"), ("c", "fact_loan", "Income"),
            ("c", "fact_loan", "Loan Amount"), ("c", "fact_loan", "Interest Rate"),
            ("c", "fact_loan", "Loan to Income"), ("c", "model_scores", "PD Score"),
            ("c", "fact_loan", "Loan Outcome")]
    q = ({"Values": {"projections": [proj(f) for f in cols]}},
         sort_by(("c", "model_scores", "PD Score"), "Descending"))
    objects = {"columnHeaders": props(fontSize=num(8), fontColor=color("#FFFFFF"), backColor=color(NAVY),
                                      wordWrap=lit("true")),
               "values": props(fontSize=num(8)),
               "total": props(totals=lit("false"))}
    ty = 72 + KH + GAP
    v.append(container(f"{p}_tbl_borrowers", "tableEx", X0, ty, W, 704 - ty, 2000, query=q, objects=objects,
                       title="Borrowers in this selection, highest predicted PD first",
                       alt="Table of individual borrowers with their loan, ratios, predicted PD and outcome.",
                       help="One row per borrower in the grade you drilled from, riskiest first. PD Score is the "
                            "model's predicted probability of default; Loan Outcome is what really happened."))
    set_mobile(v[-1], (MX, y_m, MW, 420))
    mobile_menu(v, p, y_m + 432)
    drill_field = c_expr("dim_loan_product", "Loan Grade")
    extra = {
        "filterConfig": {"filters": [{"name": "bd_drill_grade", "field": drill_field, "type": "Categorical",
                                      "howCreated": "Drillthrough"}]},
        "pageBinding": {"name": "bd_binding", "type": "Drillthrough",
                        "parameters": [{"name": "bd_drill_grade_param", "boundFilter": "bd_drill_grade",
                                        "fieldExpr": drill_field}]},
        "visibility": "HiddenInViewMode",
        "type": "Drillthrough",
    }
    write_page("p4_borrower_detail", "Borrower Detail", v, extra)


def page_tooltip():
    p = "tt"
    v = []
    for i, (m, lab, c, ic) in enumerate([("Loan Count", "Loans", NAVY, "loans"),
                                         ("Default Rate", "Default rate", RED, "warning"),
                                         ("Avg PD", "Avg predicted PD", TEAL, "gauge"),
                                         ("Defaulted Amount", "Defaulted amount", RED, "trenddown")]):
        x, y = (8 + (i % 2) * 156, 8 + (i // 2) * 112)
        v += kpi(p, i, m, x, y, 148, 104, lab, f"Tooltip card: {lab}.", ic, c, z=1000, value_size=16,
                 context=False)
    for vis in v:  # no help icons or shadows inside a tooltip
        vis["visual"]["visualContainerObjects"].pop("visualHeader", None)
        vis["visual"]["visualContainerObjects"].pop("visualHeaderTooltip", None)
    extra = {"pageBinding": {"name": "tt_binding", "type": "Tooltip", "parameters": []},
             "visibility": "HiddenInViewMode", "type": "Tooltip"}
    write_page("tt_segment_risk", "TT Segment Risk", v, extra, width=320, height=240)


# ------------------------------------------------------------------ report level files
THEME = {
    "name": "NovaRisk",
    "dataColors": [TEAL, RED, NAVY, "#F2A541", "#5B8E7D", "#8E7DBE", "#A0A7B4", "#2D9CDB"],
    "background": "#FFFFFF", "foreground": GREY_TXT, "tableAccent": TEAL,
    "good": "#2E7D32", "neutral": "#F2A541", "bad": RED,
    "textClasses": {
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": NAVY},
        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": GREY_TXT},
        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 24, "color": NAVY},
    },
    "visualStyles": {"*": {"*": {
        "border": [{"show": True, "color": {"solid": {"color": BORDER}}, "radius": 10}],
        "visualHeader": [{"show": True, "foreground": {"solid": {"color": "#6B7280"}},
                          "background": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
    }}},
}


def report_files():
    write_json(RPT / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(RPT / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": "9b2d7c41-6e3a-4f0b-8d15-2a7c9e4f0001"}})
    write_json(DEF / "version.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0"})
    # base theme copied from Desktop's built-in themes (shipped with Project 1)
    base = Path.home() / "Documents" / "SoftwareDelivery" / "SoftwareDelivery.Report" / "StaticResources" / \
        "SharedResources" / "BaseThemes" / "Fluent2-CY26SU09.json"
    target = RPT / "StaticResources" / "SharedResources" / "BaseThemes" / "Fluent2-CY26SU09.json"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(base, target)
    write_json(RPT / "StaticResources" / "RegisteredResources" / "NovaRisk.json", THEME)
    write_icons()
    registered = [{"name": "NovaRisk.json", "path": "NovaRisk.json", "type": "CustomTheme"}] + \
        [{"name": f, "path": f, "type": "Image"} for f, _, _, _ in sorted(ICONS_USED)]
    write_json(DEF / "report.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "Fluent2-CY26SU09",
                          "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.1.0"},
                          "type": "SharedResources"},
            "customTheme": {"name": "NovaRisk.json",
                            "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.1.0"},
                            "type": "RegisteredResources"}},
        "objects": {"outspacePane": props(expanded=lit("false"))},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "Fluent2-CY26SU09", "path": "BaseThemes/Fluent2-CY26SU09.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": registered}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})


PAGE_BUILDERS = {"overview": page_overview, "drivers": page_drivers, "influencers": page_influencers,
                 "policy": page_policy,
                 "detail": page_detail, "tooltip": page_tooltip}
PAGE_ORDER = ["p1_executive_overview", "p2_risk_drivers", "p5_key_influencers", "p3_approval_policy", "p4_borrower_detail",
              "tt_segment_risk"]


def main():
    # always rebuild every page: the icon list in report.json must match the pages on disk
    for key in PAGE_BUILDERS:
        PAGE_BUILDERS[key]()
    report_files()
    existing = [p for p in PAGE_ORDER if (PAGES / p / "page.json").exists()]
    write_json(PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": existing, "activePageName": existing[0]})
    print(f"Report written to {RPT}")


if __name__ == "__main__":
    main()
