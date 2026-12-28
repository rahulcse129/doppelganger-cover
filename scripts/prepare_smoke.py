"""Three fixed, synthetic GPU setup pages; NOT the Phase 2 benchmark generator."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.phase1 import digest, write_json


def prepare_smoke(output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fields = ["invoice_number", "invoice_date", "supplier", "quantity", "unit_rate",
              "subtotal", "tax_rate", "tax_amount", "total"]
    values = [
        ["SETUP-001", "2026-12-25", "Synthetic Lotus Supplies", "5", "2000.00",
         "10000.00", "18", "1800.00", "11800.00"],
        ["SETUP-002", "2026-12-26", "Synthetic River Stationery", "3", "125.50",
         "376.50", "12", "45.18", "421.68"],
        ["SETUP-003", None, "Synthetic Hill Workshop", None, None, None, None, None, "4890.30"],
    ]
    paths, labels = [], []
    # Pillow's bundled scalable font keeps the notebook portable, without a
    # machine-specific font download or a real invoice source.
    title_font = ImageFont.load_default(size=38)
    body_font = ImageFont.load_default(size=27)
    small_font = ImageFont.load_default(size=20)
    for index, row in enumerate(values):
        truth = dict(zip(fields, row))
        image = Image.new("RGB", (1240, 1500), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((55, 45, 1185, 1455), outline="#b8b8b8", width=2)
        draw.text((90, 85), "SYNTHETIC SETUP INVOICE", font=title_font, fill="#16293e")
        draw.text((90, 155), "Fictional data for model setup only. Currency: INR.", font=small_font, fill="#444444")
        y = 260
        for key, value in truth.items():
            if value is None:
                continue
            label = key.replace("_", " ").title()
            if key == "tax_rate":
                label = "Stated tax rate (%)"
            draw.text((90, y), label, font=body_font, fill="black")
            draw.text((620, y), value, font=body_font, fill="black")
            draw.line((90, y + 48, 1145, y + 48), fill="#e4e4e4", width=1)
            y += 100
        draw.text((90, 1370), "No personal, bank, PAN or Aadhaar information.", font=small_font, fill="#555555")
        path = output_dir / f"setup-{index + 1:03}.png"
        image.save(path)
        paths.append(path)
        labels.append({"document_id": path.stem, "image_sha256": digest(path.read_bytes()),
                       "truth": truth, "purpose": "phase1_smoke_only"})
    write_json(output_dir / "labels.evaluation-only.json", labels)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/generated/phase1-smoke"))
    args = parser.parse_args()
    paths = prepare_smoke(args.output)
    print(json.dumps({"images": [str(p) for p in paths], "inference_performed": False}))


if __name__ == "__main__":
    main()
