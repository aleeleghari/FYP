# pip install python-pptx
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE

PRIMARY = RGBColor(28, 95, 196)   # cobalt
ACCENT  = RGBColor(245, 247, 252) # very light
GOOD    = RGBColor(0, 128, 0)
BAD     = RGBColor(200, 0, 0)
BODY_SZ = Pt(18)
SMALL   = Pt(12)
TITLE   = Pt(44)
H2      = Pt(28)

def add_title_slide(prs, title, subtitle):
    s = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    # background band
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(2.2))
    band.fill.solid()
    band.fill.fore_color.rgb = PRIMARY
    band.line.fill.background()
    # title
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.6), prs.slide_width - Inches(1.2), Inches(1.0))
    tf = tb.text_frame; tf.clear()
    p = tf.paragraphs[0]; p.text = title; p.font.size = TITLE; p.font.bold = True; p.font.color.rgb = RGBColor(255,255,255)
    # subtitle
    tb2 = s.shapes.add_textbox(Inches(0.6), Inches(1.6), prs.slide_width - Inches(1.2), Inches(0.8))
    pf = tb2.text_frame; pf.clear()
    p2 = pf.paragraphs[0]; p2.text = subtitle; p2.font.size = Pt(18); p2.font.color.rgb = RGBColor(255,255,255)

def add_bullets_slide(prs, title, bullets):
    s = prs.slides.add_slide(prs.slide_layouts[5])  # title-only
    # title
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.6), prs.slide_width - Inches(1.2), Inches(1))
    tf = tb.text_frame; tf.text = title; tf.paragraphs[0].font.size = H2; tf.paragraphs[0].font.bold = True
    # panel
    panel = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.6), Inches(1.3), prs.slide_width - Inches(1.2), Inches(4.5))
    panel.fill.solid(); panel.fill.fore_color.rgb = ACCENT; panel.line.color.theme_color = MSO_THEME_COLOR.ACCENT_1
    # bullets
    tb2 = s.shapes.add_textbox(Inches(0.9), Inches(1.6), prs.slide_width - Inches(1.8), Inches(4.0))
    tf2 = tb2.text_frame; tf2.clear()
    for i, b in enumerate(bullets):
        p = tf2.add_paragraph() if i else tf2.paragraphs[0]
        p.text = f"• {b}"
        p.font.size = BODY_SZ

def add_rule_slide(prs, rule):
    """rule = {
        'name': str, 'why': [..], 'logic': [..], 'params': [..],
        'smelly': str, 'clean': str
    }"""
    s = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    # title
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.6), prs.slide_width - Inches(1.2), Inches(1))
    tf = tb.text_frame; tf.text = rule["name"]; tf.paragraphs[0].font.size = H2; tf.paragraphs[0].font.bold = True

    # left meta (why/logic/params)
    left = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.6), Inches(1.2), Inches(5.0), Inches(4.6))
    left.fill.solid(); left.fill.fore_color.rgb = ACCENT; left.line.color.theme_color = MSO_THEME_COLOR.ACCENT_1
    tbL = s.shapes.add_textbox(Inches(0.9), Inches(1.4), Inches(4.4), Inches(4.2))
    tfL = tbL.text_frame; tfL.clear()

    def add_label(txt):
        p = tfL.add_paragraph() if tfL.text != "" else tfL.paragraphs[0]
        p.text = txt; p.font.bold = True; p.font.size = Pt(16)

    def add_items(items):
        for it in items:
            p = tfL.add_paragraph(); p.text = f"• {it}"; p.font.size = SMALL

    add_label("Why it matters:"); add_items(rule["why"])
    add_label("How we detect it:"); add_items(rule["logic"])
    add_label("Parameters & thresholds:"); add_items(rule["params"])

    # right: smelly vs clean
    col_w = (prs.slide_width - Inches(6.0)) / 2
    x0 = Inches(6.0)
    card_bad = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x0, Inches(1.2), col_w - Inches(0.3), Inches(4.6))
    card_bad.fill.solid(); card_bad.fill.fore_color.rgb = RGBColor(255, 235, 235); card_bad.line.color.rgb = BAD
    tbB = s.shapes.add_textbox(x0 + Inches(0.25), Inches(1.3), col_w - Inches(0.8), Inches(4.4))
    tB = tbB.text_frame; tB.clear()
    pB1 = tB.paragraphs[0]; pB1.text = "❌ Smelly"; pB1.font.size = Pt(16); pB1.font.bold = True; pB1.font.color.rgb = BAD
    pB2 = tB.add_paragraph(); pB2.text = rule["smelly"]; pB2.font.size = SMALL

    card_good = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x0 + col_w, Inches(1.2), col_w - Inches(0.3), Inches(4.6))
    card_good.fill.solid(); card_good.fill.fore_color.rgb = RGBColor(232, 246, 235); card_good.line.color.rgb = GOOD
    tbG = s.shapes.add_textbox(x0 + col_w + Inches(0.25), Inches(1.3), col_w - Inches(0.8), Inches(4.4))
    tG = tbG.text_frame; tG.clear()
    pG1 = tG.paragraphs[0]; pG1.text = "✅ Non-Smelly"; pG1.font.size = Pt(16); pG1.font.bold = True; pG1.font.color.rgb = GOOD
    pG2 = tG.add_paragraph(); pG2.text = rule["clean"]; pG2.font.size = SMALL

def add_code_slide(prs, title, code_text):
    s = prs.slides.add_slide(prs.slide_layouts[5])
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.6), prs.slide_width - Inches(1.2), Inches(1))
    tf = tb.text_frame; tf.text = title; tf.paragraphs[0].font.size = H2; tf.paragraphs[0].font.bold = True
    card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.6), Inches(1.4), prs.slide_width - Inches(1.2), Inches(4.6))
    card.fill.solid(); card.fill.fore_color.rgb = RGBColor(22, 26, 30); card.line.color.rgb = RGBColor(60, 60, 60)
    tb2 = s.shapes.add_textbox(Inches(0.9), Inches(1.6), prs.slide_width - Inches(1.8), Inches(4.2))
    tf2 = tb2.text_frame; tf2.clear()
    p = tf2.paragraphs[0]; p.text = code_text; p.font.name = "Consolas"; p.font.size = SMALL; p.font.color.rgb = RGBColor(220, 220, 220)

def build_deck(slides, outfile="deck.pptx"):
    prs = Presentation()
    add_title_slide(prs, slides["title"], slides.get("subtitle",""))

    add_bullets_slide(prs, "Technologies & Packages", slides["stack"])
    add_bullets_slide(prs, "Parsing & Edge Cases We Handle", slides["edges"])

    for rule in slides["rules"]:
        add_rule_slide(prs, rule)

    add_bullets_slide(prs, "Ideal Specification (Passes All Checks)", [slides["ideal"]])

    # (optional) include a code slide with your detector signature:
    if "code" in slides:
        add_code_slide(prs, "Detector Signature (Pseudo-API)", slides["code"])

    prs.save(outfile)
    print(f"Wrote {outfile}")

# --------- Example content (shortened) ---------
slides = {
    "title": "Gauge BDD Smell Detector — Rules & Examples",
    "subtitle": "All checks • detection logic • parameters • smelly vs non-smelly • ideal spec",
    "stack": [
        "Python, regex, pandas, spaCy (noun-verb parsing for multi-action), python-pptx",
        "Windows-safe I/O, BOM/CRLF normalization"
    ],
    "edges": [
        "ATX + Setext headings; '* ' or '- ' steps",
        "Global + local tags; quote-aware detection"
    ],
    "rules": [
        {
            "name": "Multiple Actions per Step",
            "why": ["Keep steps atomic; improves reuse & failure diagnosis"],
            "logic": ["Strip quoted text, parse with spaCy; flag coordinated VERB↔VERB via 'conj' deps"],
            "params": ["spaCy model: en_core_web_sm"],
            "smelly": "* Click login and enter credentials",
            "clean": "* Click login\n* Enter credentials\n# Note: '* Sum of \"100\" and \"500\" is \"600\"' is not multi-action."
        },
        {
            "name": "Hard-Coded Data",
            "why": ["Quoted literals reduce reuse"],
            "logic": ["Flag each double-quoted literal separately"],
            "params": ["All \"...\" strings are candidates"],
            "smelly": "* Login with username \"John\" and password \"1234\"",
            "clean": "* Login with username <user> and password <pass>"
        },
        # …add your other rules similarly (Ambiguous Step, UI Dependency, etc.)
    ],
    "ideal": """tags: checkout, smoke
## Checkout — Happy Path
Authenticates and completes a normal purchase successfully.
* Open store page
* Login with username <user> and password <pass>
* Add product <sku> to cart
* Proceed to checkout
* Submit order
* Verify order confirmation is displayed within 2s""",
    "code": "detect(step) -> { smells: [...], matched_text, exact_fix }  # quote-aware; POS-based multi-action"
}

if __name__ == "__main__":
    build_deck(slides, "Beautiful_BDD_Rules.pptx")
