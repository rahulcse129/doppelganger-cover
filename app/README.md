# Submission overview page

Open `index.html` directly or serve this folder:

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory app
```

Then visit http://127.0.0.1:8765. The site is static: no build, token, API or model
server is needed. Deploy the **contents of app/** to a static host so index.html
is at its root. Public deployment and portal submission are separate actions.

The page explains the approach, shows three verified actual development responses
with original/test images, raw JSON and IDs, and reports calibration separately
from the pending held-out evaluation. Samples are recorded replay, not live
inference. Known diagnostic localization/answerability limitations are visible.
All images are synthetic; no private uploads, tokens or model weights are included.

Re-export the existing evidence:

```powershell
python -m scripts.build_submission_page
```

When the Phase 7 ZIP has passed independent review/scoring, update the final panel:

```powershell
python -m scripts.build_submission_page --heldout-metrics results/phase7-scored/metrics.json
```

The builder rejects calibration/raw summaries and incomplete/wrong-protocol final
metrics. It retains the saved samples on a clean checkout without ignored source
archives. `site-data.json` is the portable data snapshot; `site-data.js` mirrors it
so the page also works when opened as a local file. Redeploy app/ after updating.

This is a submission presentation and evidence browser. It is not the future
unseen-upload/live-model product; full Phase 8 upload/error workflows remain pending.
