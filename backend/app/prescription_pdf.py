"""Draws a prescription as a PDF, in Bangla or English. The doctor's own words are never translated."""

import re
import unicodedata
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from fpdf import FPDF

from app.booking import DHAKA
from app.pdf_safety import check_pdf

FONTS = Path(__file__).parent / "fonts"
INK, SOFT, RED = (17, 17, 17), (90, 90, 90), (165, 42, 28)

WORDS = {
    "en": {
        "title": "PRESCRIPTION", "number": "Number", "issued": "Issued", "patient": "Patient", "age": "Age",
        "years": "years", "months": "months", "registration": "BMDC registration", "medical": "Medical", "dental": "Dental",
        "verified": "Doctor verified by Medinexa AI when this was issued",
        "not_now": "This doctor is no longer verified on Medinexa AI. Ask before you use this.",
        "medicines": "Medicines", "dose": "Dose", "frequency": "How often", "duration": "For how long", "meal": "Meals",
        "before": "Before food", "after": "After food", "with": "With food", "any": "With or without food", "instructions": "Instructions",
        "advice": "Advice from the doctor", "cancelled": "CANCELLED - DO NOT USE", "superseded": "REPLACED BY A NEWER PRESCRIPTION - DO NOT USE",
        "reason": "Reason", "replaces": "This replaces an earlier prescription. Do not use the old one.",
        "status": "Status on {0}: {1}. The doctor may correct or cancel it later: check the newest status in your account.",
        "active": "active", "written": "Written by the doctor named above, not by AI.",
        "care": "Take medicines only as the doctor told you. If you feel worse or have a reaction, contact a doctor. In an emergency, call 999.",
        "page": "Page",
        "tablet": "Tablet", "capsule": "Capsule", "syrup": "Syrup", "drops": "Drops", "injection": "Injection", "inhaler": "Inhaler",
        "cream": "Cream", "ointment": "Ointment", "suppository": "Suppository", "other": "",
    },
    "bn": {
        "title": "প্রেসক্রিপশন", "number": "নম্বর", "issued": "তারিখ", "patient": "রোগী", "age": "বয়স",
        "years": "বছর", "months": "মাস", "registration": "বিএমডিসি নিবন্ধন", "medical": "মেডিকেল", "dental": "ডেন্টাল",
        "verified": "দেওয়ার সময় ডাক্তার Medinexa AI-তে যাচাইকৃত ছিলেন",
        "not_now": "এই ডাক্তার এখন আর Medinexa AI-তে যাচাইকৃত নন। ব্যবহারের আগে জেনে নিন।",
        "medicines": "ওষুধ", "dose": "মাত্রা", "frequency": "কতবার", "duration": "কতদিন", "meal": "খাবার",
        "before": "খাবারের আগে", "after": "খাবারের পরে", "with": "খাবারের সাথে", "any": "খাবারের আগে বা পরে", "instructions": "নির্দেশনা",
        "advice": "ডাক্তারের পরামর্শ", "cancelled": "বাতিল - ব্যবহার করবেন না", "superseded": "নতুন প্রেসক্রিপশন দেওয়া হয়েছে - এটি ব্যবহার করবেন না",
        "reason": "কারণ", "replaces": "এটি আগের একটি প্রেসক্রিপশনের বদলে দেওয়া। আগেরটি ব্যবহার করবেন না।",
        "status": "{0} তারিখে অবস্থা: {1}। ডাক্তার পরে সংশোধন বা বাতিল করতে পারেন: আপনার অ্যাকাউন্টে সর্বশেষ অবস্থা দেখে নিন।",
        "active": "চালু", "written": "উপরে নাম থাকা ডাক্তার এটি লিখেছেন, এআই নয়।",
        "care": "ডাক্তার যেভাবে বলেছেন শুধু সেভাবেই ওষুধ খান। খারাপ লাগলে বা প্রতিক্রিয়া হলে ডাক্তারের সাথে যোগাযোগ করুন। জরুরি অবস্থায় ৯৯৯ নম্বরে কল করুন।",
        "page": "পৃষ্ঠা",
        "tablet": "ট্যাবলেট", "capsule": "ক্যাপসুল", "syrup": "সিরাপ", "drops": "ড্রপ", "injection": "ইনজেকশন", "inhaler": "ইনহেলার",
        "cream": "ক্রিম", "ointment": "মলম", "suppository": "সাপোজিটরি", "other": "",
    },
}


@lru_cache(maxsize=1)
def _known() -> frozenset[int]:
    from fontTools.ttLib import TTFont

    return frozenset().union(*(TTFont(FONTS / f"HindSiliguri-{s}-Regular.ttf").getBestCmap() for s in ("latin", "bengali")))


def cannot_print(value: str) -> str:
    """Characters without a letter shape. A sign missing from a printed dose would be dangerous."""
    # The joiners are invisible and only shape Bangla letters.
    return "".join(sorted({c for c in unicodedata.normalize("NFC", value) if ord(c) not in _known() and c not in "\n\t\u200c\u200d"}))


def draw(p: dict, language: str, moment: datetime) -> bytes:
    w = WORDS[language]
    pdf = FPDF(format="A4")
    pdf.set_margin(16)
    pdf.set_auto_page_break(True, margin=22)
    for style, name in (("", "Regular"), ("B", "Bold")):
        pdf.add_font("latin", style, FONTS / f"HindSiliguri-latin-{name}.ttf")
        pdf.add_font("bangla", style, FONTS / f"HindSiliguri-bengali-{name}.ttf")
    pdf.set_fallback_fonts(["bangla"], exact_match=True)
    pdf.set_text_shaping(True)
    pdf.set_title(f"Prescription {p['number']}")
    pdf.set_creator("Medinexa AI")
    pdf.set_creation_date(moment)
    day = lambda value: value.astimezone(DHAKA).strftime("%d/%m/%Y")  # noqa: E731

    def pen(size, bold=False):
        # After a line in Bangla only, the library believes the English font is still in use and prints wrong
        # letters. Forgetting the name makes it really switch. `_proofread` watches over this.
        pdf.font_family = ""
        pdf.set_font("latin", "B" if bold else "", size)

    def text(value, size=10, bold=False, color=INK, gap=0.0, align="L"):
        pen(size, bold)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, size * 0.52, unicodedata.normalize("NFC", str(value)), align=align, new_x="LMARGIN", new_y="NEXT")
        if gap:
            pdf.ln(gap)

    def rule():
        pdf.set_draw_color(200, 200, 200)
        pdf.line(pdf.l_margin, pdf.get_y() + 1, pdf.w - pdf.r_margin, pdf.get_y() + 1)
        pdf.ln(4)

    dead = p["status"] != "active"
    pages_done = []

    def warn():
        pdf.set_fill_color(253, 236, 233)
        pen(12, True)
        pdf.set_text_color(*RED)
        pdf.multi_cell(0, 9, w[p["status"]], align="C", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    class_header = pdf.header

    def header():
        class_header()
        pages_done.append(1)
        if dead:  # on every page, so a single printed page cannot be mistaken for a valid one
            warn()
        elif len(pages_done) > 1:
            text(f"{w['title']} {p['number']} · {p['patient_name']}", 8, color=SOFT, gap=2)

    def footer():
        pdf.set_y(-18)
        text(f"{w['number']} {p['number']} · {w['page']} {pdf.page_no()} · Medinexa AI", 8, color=SOFT, align="C")

    pdf.header, pdf.footer = header, footer
    pdf.add_page()

    text(p["doctor_name"], 16, True)
    text(p["qualifications"], 10, color=SOFT)
    text(p["specialization"], 10, color=SOFT)
    text(f"{w['registration']}: {p['bmdc_number']} ({w[p['bmdc_type']]})", 10)
    text(f"{p['workplace']}, {p['workplace_address']}", 10, color=SOFT)
    text(w["verified"], 9, color=SOFT)
    if not p["doctor_verified_now"]:
        text(w["not_now"], 10, True, RED)
    rule()
    text(w["title"], 14, True, gap=1)
    text(f"{w['number']}: {p['number']}    {w['issued']}: {day(p['issued_at'])}", 10)
    text(f"{w['patient']}: {p['patient_name']}    {w['age']}: {p['patient_age']} {w[p['age_unit']]}", 11, True)
    if p["replaces"]:
        text(w["replaces"], 10, True, RED)
    if p["closed_reason"]:
        text(f"{w['reason']}: {p['closed_reason']}", 10, color=RED)
    rule()
    text(w["medicines"], 12, True, gap=1)
    for n, m in enumerate(p["medicines"], 1):
        lines = [f"{w['dose']}: {m['dose']}", f"{w['frequency']}: {m['frequency']}", f"{w['duration']}: {m['duration']}",
                 f"{w['meal']}: {w[m['meal']]}"] + ([f"{w['instructions']}: {m['instructions']}"] if m["instructions"] else [])
        # A medicine is not split over two pages. (The library's own way to do this mixed up letters.)
        if pdf.will_page_break(12 + 6 * (len(lines) + sum(len(line) // 80 for line in lines))):
            pdf.add_page()
        text(f"{n}. {m['name']}  {m['strength']}  {w[m['form']]}".rstrip(), 12, True)
        for line in lines:
            pen(10.5)
            pdf.set_text_color(*INK)
            pdf.set_x(pdf.l_margin + 6)
            pdf.multi_cell(0, 5.6, unicodedata.normalize("NFC", line), align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    if p["advice"]:
        rule()
        text(w["advice"], 12, True)
        text(p["advice"], 10.5, gap=2)
    rule()
    text(w["written"], 9, True)
    text(w["status"].replace("{0}", day(moment)).replace("{1}", w["active"] if not dead else w[p["status"]].split(" - ")[0]), 9, color=SOFT)
    text(w["care"], 9, color=SOFT)
    made = bytes(pdf.output())
    _proofread(made, p)
    return made


def _proofread(made: bytes, p: dict) -> None:
    """Reads the finished file back. A wrong letter in a medicine or dose could harm someone, so then nothing is sent.

    Letters and digits of English text are compared. Bangla letters change shape when drawn and cannot be read back.
    """
    printed = re.sub(r"[^A-Za-z0-9]", "", "".join(check_pdf(made)["text"]))
    for m in p["medicines"]:
        for part in ("name", "strength", "dose", "frequency", "duration", "instructions"):
            for word in re.findall(r"[A-Za-z0-9]+", m[part] or ""):
                if word not in printed:
                    raise RuntimeError("The prescription PDF did not match the prescription.")
    ordered = "".join(re.sub(r"[^A-Za-z0-9]", "", m["name"] + m["strength"]) for m in p["medicines"])
    at = 0
    for letter in ordered:
        at = printed.find(letter, at) + 1
        if not at:
            raise RuntimeError("The prescription PDF did not match the prescription.")
