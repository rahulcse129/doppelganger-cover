"""Export verified synthetic sample evidence for a portable static submission page."""

import argparse
import json
from pathlib import Path

from src.phase1 import digest

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"app"


def build(heldout_metrics=None):
    data_path=APP/"site-data.json"
    previous=json.loads(data_path.read_text(encoding="utf-8")) if data_path.exists() else {}
    review=json.loads((ROOT/"docs/PHASE6_CALIBRATION_REVIEW.json").read_text())
    pilot=json.loads((ROOT/"docs/PHASE5_PILOT_REVIEW.json").read_text())
    freeze=json.loads((ROOT/"configs/final.freeze.json").read_text())
    selected=review["selection"]["selected"]
    metrics=selected["summary"]
    data={"schema":"submission.page.v1","model":"Patram 1.5 · 7B","scope":"Metadata-assisted synthetic evaluation",
          "calibration":{"documents":30,"fields":270,"accepted":metrics["counts"]["accepted"],
                         "incorrectAccepted":metrics["counts"]["incorrect_accepted"],
                         "coverage":metrics["metrics"]["coverage"]["value"],
                         "baselineCorrect":metrics["counts"]["correct_original"],
                         "review":31,"abstain":11,"originalErrors":4,
                         "threshold":selected["threshold"],"maxTests":selected["max_tests"],"secondsBudget":50},
          "pilot":{"documents":pilot["documents"],"reads":pilot["followup_records"],
                   "passedRelations":pilot["relation_outcomes"]["pass"],"medianSeconds":pilot["median_followup_seconds"]},
          "freeze":{"sourceCommit":freeze["source_commit"],"modelRevision":"02bef1fe7f87ee19288aacca852a7314567e3d96",
                    "datasetSha256":freeze["dataset_sha256"]},
          "samples":previous.get("samples",[]),"heldout":previous.get("heldout")}
    imported=ROOT/"results/phase5-colab-import/dfb8ac4944320973"
    sample_spec=[("value_swap","mbi-2b0a860c9cceb45bf7ddb318"),
                 ("evidence_drop","mbi-2b0a860c9cceb45bf7ddb318"),
                 ("distractor_shift","mbi-9465bdbd3240902d3456aba5")]
    assets=APP/"assets"; assets.mkdir(parents=True,exist_ok=True)
    if imported.exists():
        samples=[]
        spec=json.loads((ROOT/"configs/phase5-pilot.manifest.json").read_text())
        for operator,doc_id in sample_spec:
            row=next(r for r in spec["documents"] if r["document_id"]==doc_id)
            baseline=json.loads((imported/"source/data/phase5-pilot"/row["baseline_path"]).read_text())
            document=json.loads((imported/"run/documents"/(doc_id+".json")).read_text())
            test=next(t for t in document["tests"] if json.loads((imported/"run/copies"/doc_id/(t["test_ids"][0]+".json")).read_text())["operator"]==operator)
            image=imported/"run/copies"/doc_id/(test["test_ids"][0]+".png")
            audit=json.loads(image.with_suffix(".json").read_text())
            source=imported/"source/data/phase5-pilot"/row["image_path"]
            record=json.loads((imported/"run/records"/(test["cache_key"]+".json")).read_text())["payload"]
            if digest(source.read_bytes())!=row["original_sha256"] or digest(image.read_bytes())!=audit["transformed_sha256"]:
                raise ValueError("Verified sample source/test bytes changed")
            for suffix,path in (("original",source),("test",image)):
                (assets/(operator+"-"+suffix+".png")).write_bytes(path.read_bytes())
            samples.append({"operator":operator,"documentId":doc_id,"recordId":record["record_id"],
                            "testId":test["test_ids"][0],"sourceSha256":row["original_sha256"],
                            "testSha256":audit["transformed_sha256"],"seconds":test["latency_ms"]/1000,
                            "originalImage":"assets/"+operator+"-original.png","testImage":"assets/"+operator+"-test.png",
                            "original":baseline["parsed"]["normalized"],"observed":record["parsed"]["normalized"],
                            "rawOutput":record["raw_output"],"relations":test["evaluations"][0]["relations"],
                            "origin":"Verified saved Patram development response; metadata-assisted diagnostic"})
        data["samples"]=samples
    if len(data["samples"])!=3:
        raise ValueError("Restore the three verified samples before exporting the page")
    if heldout_metrics:
        report=json.loads(Path(heldout_metrics).read_text(encoding="utf-8"))
        if (report.get("phase")!=7 or report.get("documents")!=50 or report.get("scope")!="metadata_assisted_synthetic_only"
                or report.get("source_protocol_sha256")!=digest((ROOT/"configs/phase7.protocol.json").read_bytes())
                or report.get("review_new_model_calls")!=0):
            raise ValueError("Use the independently reviewed 50-page Phase 7 metrics.json, not calibration or raw summaries")
        cover=report["methods"]["cover"]
        if cover["counts"]["fields"]!=450 or cover["counts"]["documents"]!=50:
            raise ValueError("Incomplete held-out denominators")
        data["heldout"]={"documents":50,"accepted":cover["counts"].get("accepted",0),
                         "incorrectAccepted":cover["counts"].get("incorrect_accepted",0),
                         "coverage":cover["metrics"]["coverage"]["value"],
                         "selectiveRisk":cover["metrics"]["selective_risk"]["value"],
                         "protocolSha256":report["source_protocol_sha256"]}
        (APP/"evidence").mkdir(exist_ok=True)
        (APP/"evidence/heldout-metrics.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    evidence=APP/"evidence"; evidence.mkdir(exist_ok=True)
    for source,name in ((ROOT/"docs/PHASE6_CALIBRATION_REVIEW.json","calibration-review.json"),
                        (ROOT/"docs/PHASE5_PILOT_REVIEW.json","pilot-review.json"),
                        (ROOT/"configs/final.freeze.json","freeze.json")):
        (evidence/name).write_bytes(source.read_bytes())
    text=json.dumps(data,indent=2,ensure_ascii=True)
    data_path.write_text(text+"\n",encoding="utf-8")
    (APP/"site-data.js").write_text("window.PATRAM_PAGE_DATA = "+text+";\n",encoding="utf-8")
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heldout-metrics",type=Path)
    args=parser.parse_args()
    data=build(args.heldout_metrics)
    print(json.dumps({"page":"app/index.html","verified_samples":len(data["samples"]),
                      "heldout_status":"verified" if data["heldout"] else "pending","model_calls":0}))


if __name__=="__main__":
    main()
