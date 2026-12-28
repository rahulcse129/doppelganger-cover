"""Seeded synthetic invoice rendering and evaluation-only annotations."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import io
import json
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, __version__ as PILLOW_VERSION

from src.phase1 import canonical, digest
from src.schema import FieldId, Invoice

VERSION = "morphbench-india.v1"
FIELDS = tuple(field.value for field in FieldId)
COUNTS = {"development": 20, "calibration": 30, "held_out": 50}
PROFILES = ("complete", "indian_grouping", "textual_date", "absent_tax", "ambiguous_date",
            "absent_supplier", "mild_scan", "distractors", "repeated_total", "zero_amounts")


@dataclass(frozen=True)
class Layout:
    family: str
    split: str
    cells: tuple
    size: tuple = (1240, 1600)
    accent: str = "#203d54"


def cells(**positions):
    return tuple((field, *positions[field]) for field in FIELDS)


LAYOUTS = (
    Layout("stacked_ledger", "development", tuple((f, 90, 225 + i * 110, 1060, 96) for i, f in enumerate(FIELDS))),
    Layout("classic_items", "development", cells(
        supplier=(80, 190, 1080, 115), invoice_number=(80, 350, 480, 100), invoice_date=(680, 350, 480, 100),
        quantity=(80, 580, 300, 110), unit_rate=(430, 580, 300, 110), subtotal=(780, 580, 380, 110),
        tax_rate=(630, 850, 230, 110), tax_amount=(890, 850, 270, 110), total=(630, 1060, 530, 120))),
    Layout("supplier_sidebar", "calibration", cells(
        supplier=(80, 240, 310, 200), invoice_number=(440, 210, 330, 110), invoice_date=(820, 210, 330, 110),
        quantity=(440, 500, 210, 115), unit_rate=(690, 500, 220, 115), subtotal=(940, 500, 220, 115),
        tax_rate=(440, 800, 210, 115), tax_amount=(690, 800, 460, 115), total=(440, 1050, 710, 130)), accent="#394b37"),
    Layout("narrow_receipt", "calibration", cells(
        supplier=(360, 225, 520, 120), invoice_number=(360, 385, 520, 90), invoice_date=(360, 495, 520, 90),
        quantity=(360, 640, 160, 110), unit_rate=(550, 640, 330, 110), subtotal=(360, 815, 520, 100),
        tax_rate=(360, 965, 200, 110), tax_amount=(590, 965, 290, 110), total=(360, 1130, 520, 120))),
    Layout("landscape_register", "calibration", cells(
        supplier=(80, 190, 650, 110), invoice_number=(820, 190, 320, 110), invoice_date=(1190, 190, 320, 110),
        quantity=(80, 430, 250, 110), unit_rate=(400, 430, 400, 110), subtotal=(900, 430, 610, 110),
        tax_rate=(80, 650, 300, 110), tax_amount=(440, 650, 400, 110), total=(950, 650, 560, 110)), size=(1600, 1100)),
    Layout("split_panels", "held_out", cells(
        invoice_number=(80, 210, 480, 110), invoice_date=(80, 365, 480, 110), supplier=(680, 210, 480, 140),
        quantity=(80, 650, 250, 110), unit_rate=(370, 650, 350, 110), subtotal=(790, 650, 370, 110),
        tax_rate=(80, 1000, 250, 110), tax_amount=(370, 1000, 350, 110), total=(790, 1000, 370, 130))),
    Layout("footer_summary", "held_out", cells(
        supplier=(80, 200, 500, 130), invoice_number=(700, 200, 460, 100), invoice_date=(700, 350, 460, 100),
        quantity=(80, 620, 400, 110), unit_rate=(650, 620, 510, 110), subtotal=(80, 1050, 250, 140),
        tax_rate=(360, 1050, 240, 140), tax_amount=(630, 1050, 250, 140), total=(910, 1050, 250, 140)), accent="#553f43"),
    Layout("boxed_nine_grid", "held_out", tuple((f, 80 + (i % 3) * 370, 260 + (i // 3) * 300, 340, 175)
                                                for i, f in enumerate(FIELDS)), accent="#42425a"),
    Layout("summary_left", "held_out", cells(
        supplier=(510, 200, 650, 130), invoice_number=(510, 380, 300, 110), invoice_date=(850, 380, 310, 110),
        quantity=(510, 650, 250, 120), unit_rate=(810, 650, 350, 120), subtotal=(80, 900, 340, 110),
        tax_rate=(80, 690, 340, 110), tax_amount=(80, 1090, 340, 110), total=(80, 430, 340, 150)), accent="#4a452c"),
    Layout("commercial_blocks", "held_out", cells(
        supplier=(80, 230, 500, 130), invoice_number=(700, 230, 450, 100), invoice_date=(700, 390, 450, 100),
        quantity=(80, 560, 240, 110), unit_rate=(350, 560, 300, 110), subtotal=(80, 820, 420, 110),
        tax_rate=(600, 750, 220, 110), tax_amount=(860, 750, 290, 110), total=(600, 1060, 550, 130)), accent="#2a514e"),
)

RELATIONS = (
    {"kind": "product", "fields": ["quantity", "unit_rate", "subtotal"]},
    {"kind": "percentage", "fields": ["subtotal", "tax_rate", "tax_amount"]},
    {"kind": "sum", "fields": ["subtotal", "tax_amount", "total"]},
)


def family_assignments():
    return {layout.family: layout.split for layout in LAYOUTS}


def generator_identity():
    return {"version": VERSION, "pillow": PILLOW_VERSION,
            "code_sha256": digest(canonical({name: digest(Path(name).read_bytes()) for name in
                                             ("src/dataset.py", "scripts/generate.py")}))}


def indian_number(value):
    whole, dot, fraction = value.partition(".")
    if len(whole) > 3:
        last, front = whole[-3:], whole[:-3]
        parts = []
        while front:
            parts.insert(0, front[-2:])
            front = front[:-2]
        whole = ",".join(parts + [last])
    return whole + (dot + fraction if dot else "")


def make_values(rng, profile):
    quantity = Decimal("1.5") if profile == "textual_date" else Decimal(rng.randint(1, 18))
    rate = Decimal(rng.randint(25000, 25000000)) / 100
    tax_rate = Decimal(rng.choice([0, 5, 12, 18]))
    if profile == "zero_amounts":
        rate, tax_rate = Decimal(0), Decimal(0)
    subtotal = (quantity * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax = (subtotal * tax_rate / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = subtotal + tax
    source_date = date(2026, 9, 15) + timedelta(days=rng.randint(0, 90))
    values = dict(zip(FIELDS, [f"INV-{rng.randrange(10**8):08}", source_date.isoformat(),
        rng.choice(["Lotus Workshop Supplies", "River Paper Trading", "Hill Tools Collective", "Meadow Packaging Works"]),
        str(quantity), f"{rate:.2f}", f"{subtotal:.2f}", str(tax_rate), f"{tax:.2f}", f"{total:.2f}"]))
    truth = values.copy()
    if profile == "textual_date":
        month = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")[source_date.month - 1]
        values["invoice_date"] = f"{source_date.day:02} {month} {source_date.year}"
    elif profile == "ambiguous_date":
        values["invoice_date"], truth["invoice_date"] = "03/04/2026", None
    elif profile == "absent_tax":
        for field in ("tax_rate", "tax_amount"):
            truth[field] = values[field] = None
    elif profile == "absent_supplier":
        truth["supplier"] = values["supplier"] = None
    elif profile == "repeated_total":
        truth["invoice_date"] = values["invoice_date"] = None
    for field in ("unit_rate", "subtotal", "tax_amount", "total"):
        if values[field] is not None:
            number = indian_number(values[field]) if profile == "indian_grouping" else values[field]
            values[field] = ("Rs. " if profile == "indian_grouping" else "INR ") + number
    if values["tax_rate"] is not None:
        values["tax_rate"] += "%"
    Invoice.model_validate(truth)
    return truth, values


def wrapped(draw, text, font, width):
    words, lines = text.split(), []
    for word in words:
        if not lines or draw.textbbox((0, 0), lines[-1] + " " + word, font=font)[2] > width:
            lines.append(word)
        else:
            lines[-1] += " " + word
    return "\n".join(lines)


def draw_fit(draw, text, x, y, width, height, maximum=28, minimum=18, fill="black"):
    for size in range(maximum, minimum - 1, -1):
        font = ImageFont.load_default(size=size)
        rendered = wrapped(draw, text, font, width)
        b = draw.multiline_textbbox((0, 0), rendered, font=font, spacing=4)
        if b[2] - b[0] <= width and b[3] - b[1] <= height:
            draw.multiline_text((x - b[0], y - b[1]), rendered, font=font, spacing=4, fill=fill)
            return [x, y, x + b[2] - b[0], y + b[3] - b[1]], size
    raise ValueError(f"Text cannot fit its declared cell: {text}")


def render_document(layout, seed, index):
    document_seed = int(digest(canonical([seed, layout.family, index]))[:16], 16)
    rng = random.Random(document_seed)
    profile = PROFILES[index % len(PROFILES)]
    truth, displayed = make_values(rng, profile)
    image = Image.new("RGB", layout.size, "white")
    draw = ImageDraw.Draw(image)
    width, height = layout.size
    draw.rectangle((40, 35, width - 40, 135), fill=layout.accent)
    draw_fit(draw, "INVOICE", 80, 57, width - 160, 55, maximum=40, fill="white")
    draw_fit(draw, "Fictional invoice - one line item - currency INR", 80, 153, width - 160, 30, maximum=20)
    regions, label_regions, sizes = {field: [] for field in FIELDS}, {}, []
    bilingual = layout.family in {"supplier_sidebar", "boxed_nine_grid", "commercial_blocks"}
    aliases = {"supplier": "Supplier / Vikreta", "total": "Total / Kul", "quantity": "Quantity / Matra"}
    for field, x, y, w, h in layout.cells:
        draw.rectangle((x - 8, y - 7, x + w + 8, y + h), outline="#cbd1d5", width=1)
        label = aliases.get(field, field.replace("_", " ").title()) if bilingual else field.replace("_", " ").title()
        label_regions[field], _ = draw_fit(draw, label, x, y, w, 25, maximum=18, minimum=14, fill=layout.accent)
        if displayed[field] is not None:
            box, size = draw_fit(draw, displayed[field], x, y + 33, w, h - 40, maximum=30 if field == "total" else 28)
            regions[field].append(box)
            sizes.append(size)
    draw_fit(draw, "Line item: Workshop supplies", 80, height - 310, width - 160, 25, maximum=18)
    assumptions = "One item. Subtotal = quantity x rate. Tax = subtotal x stated tax rate / 100. Total = subtotal + tax."
    draw_fit(draw, assumptions, 80, height - 265, width - 160, 40, maximum=15, minimum=13)
    draw_fit(draw, "Amounts rounded to 0.01 INR; no discounts or other charges.", 80, height - 215, width - 160, 25, maximum=15, minimum=13)
    extra = []
    if profile == "repeated_total":
        draw_fit(draw, "Amount due (same invoice)", width - 470, height - 155, 370, 23, maximum=17, minimum=14)
        box, size = draw_fit(draw, displayed["total"], width - 470, height - 120, 370, 65)
        regions["total"].append(box)
        sizes.append(size)
    if profile == "distractors":
        text = f"Previous invoice total: INR {rng.randint(1000, 90000)}.00. Purchase order date: 2026-08-21."
        box, _ = draw_fit(draw, text, 80, height - 155, width - 160, 90, maximum=21)
        extra.append({"role": "unrelated_previous_invoice_and_order", "text": text, "box": box})
    draw_fit(draw, "SYNTHETIC DATA - NO REAL PERSONAL OR BANK INFORMATION", 80, height - 42, width - 160, 22, maximum=15, minimum=13)
    if profile == "mild_scan":
        image = ImageEnhance.Contrast(image.convert("L")).enhance(0.85).filter(ImageFilter.GaussianBlur(0.25))
        compressed = io.BytesIO()
        image.save(compressed, format="JPEG", quality=82)
        compressed.seek(0)
        with Image.open(compressed) as decoded:
            image = decoded.convert("RGB")
    data = io.BytesIO()
    image.save(data, format="PNG")
    document_id = "mbi-" + digest(canonical([VERSION, seed, layout.family, index]))[:24]
    answerability = {field: ("ambiguous" if field == "invoice_date" and profile == "ambiguous_date" else
                             "absent" if truth[field] is None else "supported") for field in FIELDS}
    dependencies = {field: sorted({other for relation in RELATIONS if field in relation["fields"]
                                   for other in relation["fields"] if other != field}) for field in FIELDS}
    annotation = {
        "document_id": document_id, "template_family": layout.family, "split": layout.split,
        "seed": document_seed, "profile": profile, "parent_document_id": None,
        "truth": truth, "displayed_values": displayed, "answerability": answerability,
        "label_policy": "explicitly_stated_only_no_inferred_values",
        "regions": regions, "label_regions": label_regions, "distractors": extra,
        "dependencies": dependencies, "relations": RELATIONS,
        "removal_guard": "Absent direct values may be derivable. Remove all redundant and derivable evidence before expecting null.",
        "language": "English+Hindi_transliterated" if bilingual else "English",
        "image_size": list(layout.size), "minimum_value_font_size": min(sizes),
        "capture": "mild_grayscale_blur_jpeg" if profile == "mild_scan" else "clean_render",
        "permission": "original_synthetic_data_apache_2_0",
    }
    return data.getvalue(), annotation
