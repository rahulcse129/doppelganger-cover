"""Two-page written project brief, distinct from an editable slide deck."""

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

ROOT=Path(__file__).resolve().parents[1]


def build():
    output=ROOT/"output/pdf/doppelganger-cover-project-brief.pdf"
    output.parent.mkdir(parents=True,exist_ok=True)
    pdfmetrics.registerFont(TTFont("Segoe",r"C:\Windows\Fonts\segoeui.ttf"))
    pdfmetrics.registerFont(TTFont("SegoeBold",r"C:\Windows\Fonts\segoeuib.ttf"))
    ink=colors.HexColor("#153b35"); muted=colors.HexColor("#61736c"); paper=colors.HexColor("#f7f6f1")
    width,height=A4; margin=45; content=width-2*margin
    c=canvas.Canvas(str(output),pagesize=A4)
    c.setTitle("Doppelgänger + COVER - project brief")
    body=ParagraphStyle("body",fontName="Segoe",fontSize=10,leading=15,textColor=muted,alignment=TA_LEFT)
    def text(value,x,y,w=content,size=10,bold=False,color=None):
        style=ParagraphStyle("p",parent=body,fontName="SegoeBold" if bold else "Segoe",fontSize=size,
                             leading=size*1.3,textColor=color or muted)
        paragraph=Paragraph(value,style); _,h=paragraph.wrap(w,height)
        paragraph.drawOn(c,x,y-h)
        return y-h
    def page(number,kicker):
        c.setFillColor(paper); c.rect(0,0,width,height,fill=1,stroke=0)
        text(kicker,margin,height-35,size=8,bold=True,color=ink)
        c.setStrokeColor(colors.HexColor("#d9dfd6")); c.line(margin,37,width-margin,37)
        text("Doppelgänger + COVER | Synthetic diagnostic research",margin,29,size=7)
        text(str(number)+" / 2",width-75,29,w=40,size=7)
    data=json.loads((ROOT/"app/site-data.json").read_text())
    page(1,"TRACK3: ZERO SILENT ERROR (HUGGING FACE MODEL)")
    y=text("Doppelgänger + COVER",margin,height-72,size=27,bold=True,color=ink)
    y=text("Budgeted evidence verification for Patram invoice extraction",margin,y-10,size=13,color=ink)
    y=text("Verified calibration and recorded examples. Final held-out results are pending.",margin,y-13,size=9,bold=True)
    y=text("The problem",margin,y-22,size=15,bold=True,color=ink)
    y=text("A plausible JSON extraction can still misread an invoice. We test whether the reader follows controlled source changes, while retaining the original image and original predictions.",margin,y-10)
    y=text("How it works",margin,y-18,size=15,bold=True,color=ink)
    steps=[("1. Read", "Patram 1.5 extracts nine explicitly supported invoice fields; raw outputs, normalization and native nulls are preserved."),
           ("2. Construct", "Create eligible edits using validated source regions and dependency guards. Skip unsafe or unknown localization."),
           ("3. Select and share", "COVER ranks tests by risk, shared field coverage and cost. Each selected image read checks several applicable relations."),
           ("4. Decide", "Accept the original value only when the frozen policy permits it; otherwise review or abstain. Replacement values are never corrections.")]
    for title,description in steps:
        y=text(title,margin,y-12,w=130,size=10,bold=True,color=ink)
        y=text(description,margin+133,y+14,w=content-133,size=9)-3
    y=text("Three controlled edits",margin,y-17,size=15,bold=True,color=ink)
    operators=[("ValueSwap","Read the replacement; preserve unrelated supported values."),
               ("EvidenceDrop","Remove direct, repeated and derivable evidence; expect native nulls."),
               ("DistractorShift","Change an independent field; check target invariance.")]
    top=y-12; col=(content-24)/3
    for i,(name,description) in enumerate(operators):
        x=margin+i*(col+12)
        c.setFillColor(colors.HexColor("#e8ede1")); c.roundRect(x,top-89,col,89,7,fill=1,stroke=0)
        text(name,x+11,top-11,w=col-22,size=10,bold=True,color=ink)
        text(description,x+11,top-34,w=col-22,size=9)
    y=top-112
    y=text("A genuine recorded example",margin,y,size=15,bold=True,color=ink)
    sample=data["samples"][0]
    top=y-12
    for i,(label,image) in enumerate((("ORIGINAL",sample["originalImage"]),("VALUE SWAP TEST",sample["testImage"]))):
        x=margin+i*125
        text(label,x,top,w=116,size=7,bold=True,color=ink)
        c.drawImage(str(ROOT/"app"/image),x,top-158,width=116,height=140,preserveAspectRatio=True,anchor="c",mask="auto")
    text("Recorded replay, not live inference",margin+264,top,w=content-264,size=10,bold=True,color=ink)
    text("The invoice number changes from INV-58422631 to VS-95c1d3a5. Patram reads the replacement. All eight applicable relations pass on this saved test.",margin+264,top-38,w=content-264,size=9)
    text("Evidence uses generator-derived regions and answerability. Agreement does not prove that an original answer is correct.",margin+264,top-111,w=content-264,size=8)
    c.showPage(); page(2,"MEASURED EVIDENCE AND REPRODUCTION")
    y=text("Verified evidence so far",margin,height-72,size=23,bold=True,color=ink)
    y=text("Calibration only: 30 synthetic invoices, three isolated template families, 270 fields.",margin,y-11,size=10)
    top=y-22
    rows=[("Original normalized exact match","266 / 270 (98.52%)"),("Accepted coverage","228 / 270 (84.44%)"),
          ("Observed incorrect accepted values","0 / 228"),("Correct answerable originals withheld","27 / 255 (10.59%)"),
          ("Development pilot","66 passed relations / 8 follow-up reads")]
    for i,(label,value) in enumerate(rows):
        yy=top-i*32
        c.setFillColor(colors.HexColor("#e8ede1") if i%2==0 else colors.white)
        c.rect(margin,yy-30,content,30,fill=1,stroke=0)
        text(label,margin+10,yy-6,w=280,size=9)
        text(value,margin+289,yy-6,w=content-300,size=9,bold=True,color=ink)
    y=top-len(rows)*32-16
    y=text("What these results do not establish",margin,y,size=14,bold=True,color=ink)
    y=text("Four baseline errors were withheld by known diagnostic metadata: three ambiguous dates and one hallucinated supplier. None was detected by a failed transformation. Zero observed accepted errors is not a guarantee of future risk or automatic runtime error detection.",margin,y-10,size=10)
    y=text("Frozen setting",margin,y-23,size=14,bold=True,color=ink)
    y=text("One follow-up, 50-second estimated admission budget, threshold 0.25. Selected on calibration only. Original values remain immutable; in-flight time overruns are reported rather than hidden.",margin,y-9,size=10)
    y=text("Final evaluation status",margin,y-23,size=14,bold=True,color=ink)
    y=text("The 50-invoice held-out protocol compares vanilla, self-check, fixed-order, random, exhaustive and COVER. Final outputs and independent scoring remain pending; no held-out numerical result is claimed here.",margin,y-9,size=10)
    y=text("Implementation and reproduction",margin,y-23,size=14,bold=True,color=ink)
    y=text("Python, Pydantic and Pillow support evidence construction, dependency checks and audit records. Actual Patram inference uses pinned PyTorch/Transformers on Colab T4 with partial 4-bit quantization. Self-contained notebooks retain raw responses, costs, source hashes and zero-call replay.",margin,y-9,size=10)
    y=text("Open app/index.html for the recorded-evidence webpage. For actual inference, upload notebooks/phase7_colab.ipynb to Colab, enable HF_TOKEN Secrets and run the seven cells in the matching frozen environment. The webpage itself does not run a live model.",margin,y-11,size=9)
    y=text("Remaining boundaries",margin,y-22,size=14,bold=True,color=ink)
    y=text("Automatic localization, external public-data evaluation and eligibility of partial quantization remain unverified. The novel practice page demonstrates safe review when localization is unknown, not calibrated runtime acceptance.",margin,y-9,size=9)
    text("Evidence receipts: PHASE5_PILOT_REVIEW.json; PHASE6_CALIBRATION_REVIEW.json; final.freeze.json. Model revision: 02bef1fe7f87ee19288aacca852a7314567e3d96.",margin,y-15,size=7)
    c.save()
    return output


if __name__=="__main__":
    print(build())
