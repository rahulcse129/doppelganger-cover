"""Create a labelled contact sheet for human dataset layout/legibility review."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from src.dataset import LAYOUTS, PROFILES


def create_preview(root, output):
    root, output = Path(root), Path(output)
    records = []
    for path in sorted((root / "evaluation").glob("*/truth.jsonl")):
        records.extend(json.loads(line) for line in path.read_text().splitlines())
    sheet = Image.new("RGB", (1750, 1100), "#e7ebef")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=16)
    for index, layout in enumerate(LAYOUTS):
        wanted = PROFILES[index % len(PROFILES)]
        candidates = [row for row in records if row["template_family"] == layout.family]
        row = next((r for r in candidates if r["profile"] == wanted), candidates[0])
        x, y = (index % 5) * 350 + 12, (index // 5) * 550 + 12
        with Image.open(root / row["image_path"]) as source:
            thumb = ImageOps.contain(source.convert("RGB"), (326, 470))
        sheet.paste(thumb, (x + (326 - thumb.width) // 2, y))
        draw.text((x, y + 480), layout.family, font=font, fill="#132538")
        draw.text((x, y + 502), f"{layout.split} / {row['profile']}", font=font, fill="#34475b")
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/generated/morphbench-india-v1"))
    parser.add_argument("--output", type=Path, default=Path("docs/phase2-layout-preview.png"))
    args = parser.parse_args()
    print(create_preview(args.dataset, args.output))


if __name__ == "__main__":
    main()
