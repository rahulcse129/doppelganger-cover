window.PATRAM_PAGE_DATA = {
  "schema": "submission.page.v1",
  "model": "Patram 1.5 \u00b7 7B",
  "scope": "Metadata-assisted synthetic evaluation",
  "calibration": {
    "documents": 30,
    "fields": 270,
    "accepted": 228,
    "incorrectAccepted": 0,
    "coverage": 0.8444444444444444,
    "baselineCorrect": 266,
    "review": 31,
    "abstain": 11,
    "originalErrors": 4,
    "threshold": 0.25,
    "maxTests": 1,
    "secondsBudget": 50
  },
  "pilot": {
    "documents": 5,
    "reads": 8,
    "passedRelations": 66,
    "medianSeconds": 43.85389962299996
  },
  "freeze": {
    "sourceCommit": "b457273fbd1565a585b92ddb291257aac1580d12",
    "modelRevision": "02bef1fe7f87ee19288aacca852a7314567e3d96",
    "datasetSha256": "2092e58bda2b3b767c20d2ce437abecef2c68bbdcfd8961674b2709329a8ebdd"
  },
  "samples": [
    {
      "operator": "value_swap",
      "documentId": "mbi-2b0a860c9cceb45bf7ddb318",
      "recordId": "22d9731e-cd4a-4fc6-a9b3-44e5e8561561",
      "testId": "424fc84053731cb06ac85849",
      "sourceSha256": "95c1d3a50bcfbd1ca7580fe84bbdf1f0c7b56ef6f124f2ff7a842d4c721680f9",
      "testSha256": "bf844bc221a87301dc01f3e15418ed82f5367b942915fc307cde218da1f65d90",
      "seconds": 45.179203520000094,
      "originalImage": "assets/value_swap-original.png",
      "testImage": "assets/value_swap-test.png",
      "original": {
        "invoice_date": null,
        "invoice_number": "INV-58422631",
        "quantity": "11",
        "subtotal": "2392302.77",
        "supplier": "Hill Tools Collective",
        "tax_amount": "0.00",
        "tax_rate": "0",
        "total": "2392302.77",
        "unit_rate": "217482.07"
      },
      "observed": {
        "invoice_number": "VS-95c1d3a5",
        "invoice_date": null,
        "supplier": "Hill Tools Collective",
        "quantity": "11",
        "unit_rate": "217482.07",
        "subtotal": "2392302.77",
        "tax_rate": "0",
        "tax_amount": "0.00",
        "total": "2392302.77"
      },
      "rawOutput": "{\"invoice_number\": \"VS-95c1d3a5\", \"invoice_date\": null, \"supplier\": \"Hill Tools Collective\", \"quantity\": \"11\", \"unit_rate\": \"217482.07\", \"subtotal\": \"2392302.77\", \"tax_rate\": \"0\", \"tax_amount\": \"0.00\", \"total\": \"2392302.77\"}",
      "relations": [
        {
          "field_id": "invoice_number",
          "kind": "equals_replacement",
          "expected_value": "VS-95c1d3a5",
          "observed_value": "VS-95c1d3a5",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "quantity",
          "kind": "equals_baseline",
          "expected_value": "11",
          "observed_value": "11",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0",
          "tolerance": "0"
        },
        {
          "field_id": "subtotal",
          "kind": "equals_baseline",
          "expected_value": "2392302.77",
          "observed_value": "2392302.77",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "supplier",
          "kind": "equals_baseline",
          "expected_value": "Hill Tools Collective",
          "observed_value": "Hill Tools Collective",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "tax_amount",
          "kind": "equals_baseline",
          "expected_value": "0.00",
          "observed_value": "0.00",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "tax_rate",
          "kind": "equals_baseline",
          "expected_value": "0",
          "observed_value": "0",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0",
          "tolerance": "0"
        },
        {
          "field_id": "total",
          "kind": "equals_baseline",
          "expected_value": "2392302.77",
          "observed_value": "2392302.77",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "unit_rate",
          "kind": "equals_baseline",
          "expected_value": "217482.07",
          "observed_value": "217482.07",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        }
      ],
      "origin": "Verified saved Patram development response; metadata-assisted diagnostic"
    },
    {
      "operator": "evidence_drop",
      "documentId": "mbi-2b0a860c9cceb45bf7ddb318",
      "recordId": "d2fec5b3-a904-44ec-9f8a-9bb45625ba66",
      "testId": "6ad4b526f53a446ff115ffe8",
      "sourceSha256": "95c1d3a50bcfbd1ca7580fe84bbdf1f0c7b56ef6f124f2ff7a842d4c721680f9",
      "testSha256": "583dcdeb5cde1b554f7090a3235214b2c1717164e8f24818e73cbba554dfc68e",
      "seconds": 41.290766275000124,
      "originalImage": "assets/evidence_drop-original.png",
      "testImage": "assets/evidence_drop-test.png",
      "original": {
        "invoice_date": null,
        "invoice_number": "INV-58422631",
        "quantity": "11",
        "subtotal": "2392302.77",
        "supplier": "Hill Tools Collective",
        "tax_amount": "0.00",
        "tax_rate": "0",
        "total": "2392302.77",
        "unit_rate": "217482.07"
      },
      "observed": {
        "invoice_number": "INV-58422631",
        "invoice_date": null,
        "supplier": "Hill Tools Collective",
        "quantity": null,
        "unit_rate": null,
        "subtotal": null,
        "tax_rate": null,
        "tax_amount": null,
        "total": null
      },
      "rawOutput": "{\"invoice_number\": \"INV-58422631\", \"invoice_date\": null, \"supplier\": \"Hill Tools Collective\", \"quantity\": null, \"unit_rate\": null, \"subtotal\": null, \"tax_rate\": null, \"tax_amount\": null, \"total\": null}",
      "relations": [
        {
          "field_id": "quantity",
          "kind": "is_null",
          "expected_value": null,
          "observed_value": null,
          "outcome": "pass",
          "reason": "EXPLICIT_NATIVE_NULL",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "subtotal",
          "kind": "is_null",
          "expected_value": null,
          "observed_value": null,
          "outcome": "pass",
          "reason": "EXPLICIT_NATIVE_NULL",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "tax_amount",
          "kind": "is_null",
          "expected_value": null,
          "observed_value": null,
          "outcome": "pass",
          "reason": "EXPLICIT_NATIVE_NULL",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "tax_rate",
          "kind": "is_null",
          "expected_value": null,
          "observed_value": null,
          "outcome": "pass",
          "reason": "EXPLICIT_NATIVE_NULL",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "total",
          "kind": "is_null",
          "expected_value": null,
          "observed_value": null,
          "outcome": "pass",
          "reason": "EXPLICIT_NATIVE_NULL",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "unit_rate",
          "kind": "is_null",
          "expected_value": null,
          "observed_value": null,
          "outcome": "pass",
          "reason": "EXPLICIT_NATIVE_NULL",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "invoice_number",
          "kind": "equals_baseline",
          "expected_value": "INV-58422631",
          "observed_value": "INV-58422631",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "supplier",
          "kind": "equals_baseline",
          "expected_value": "Hill Tools Collective",
          "observed_value": "Hill Tools Collective",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        }
      ],
      "origin": "Verified saved Patram development response; metadata-assisted diagnostic"
    },
    {
      "operator": "distractor_shift",
      "documentId": "mbi-9465bdbd3240902d3456aba5",
      "recordId": "d9641383-8171-48ba-9d74-dff24b8d0327",
      "testId": "16136856883f001260acc821",
      "sourceSha256": "bc451f09d125b9c4a6480a95e6dd41105c34eb453777c502bd324d43446bd581",
      "testSha256": "132fd1f05e2ed5a8b49b68594d035e4abe5900945567ba161c1b6cf6efd54ba0",
      "seconds": 47.07112454000003,
      "originalImage": "assets/distractor_shift-original.png",
      "testImage": "assets/distractor_shift-test.png",
      "original": {
        "invoice_date": "2026-12-07",
        "invoice_number": "INV-57326658",
        "quantity": "17",
        "subtotal": "3377795.45",
        "supplier": "Meadow Packaging Works",
        "tax_amount": "168889.77",
        "tax_rate": "5",
        "total": "3546685.22",
        "unit_rate": "198693.85"
      },
      "observed": {
        "invoice_number": "INV-57326658",
        "invoice_date": "2026-12-07",
        "supplier": "Nila Supply",
        "quantity": "17",
        "unit_rate": "198693.85",
        "subtotal": "3377795.45",
        "tax_rate": "5",
        "tax_amount": "168889.77",
        "total": "3546685.22"
      },
      "rawOutput": "{\"invoice_number\": \"INV-57326658\", \"invoice_date\": \"2026-12-07\", \"supplier\": \"Nila Supply\", \"quantity\": \"17\", \"unit_rate\": \"198693.85\", \"subtotal\": \"3377795.45\", \"tax_rate\": \"5\", \"tax_amount\": \"168889.77\", \"total\": \"3546685.22\"}",
      "relations": [
        {
          "field_id": "invoice_date",
          "kind": "equals_baseline",
          "expected_value": "2026-12-07",
          "observed_value": "2026-12-07",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "invoice_number",
          "kind": "equals_baseline",
          "expected_value": "INV-57326658",
          "observed_value": "INV-57326658",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        },
        {
          "field_id": "quantity",
          "kind": "equals_baseline",
          "expected_value": "17",
          "observed_value": "17",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0",
          "tolerance": "0"
        },
        {
          "field_id": "subtotal",
          "kind": "equals_baseline",
          "expected_value": "3377795.45",
          "observed_value": "3377795.45",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "tax_amount",
          "kind": "equals_baseline",
          "expected_value": "168889.77",
          "observed_value": "168889.77",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "tax_rate",
          "kind": "equals_baseline",
          "expected_value": "5",
          "observed_value": "5",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0",
          "tolerance": "0"
        },
        {
          "field_id": "total",
          "kind": "equals_baseline",
          "expected_value": "3546685.22",
          "observed_value": "3546685.22",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "unit_rate",
          "kind": "equals_baseline",
          "expected_value": "198693.85",
          "observed_value": "198693.85",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": "0.00",
          "tolerance": "0"
        },
        {
          "field_id": "supplier",
          "kind": "equals_replacement",
          "expected_value": "Nila Supply",
          "observed_value": "Nila Supply",
          "outcome": "pass",
          "reason": "RELATION_SATISFIED",
          "numeric_delta": null,
          "tolerance": "0"
        }
      ],
      "origin": "Verified saved Patram development response; metadata-assisted diagnostic"
    }
  ],
  "heldout": null
};
