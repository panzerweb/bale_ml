# Sanitized source fixture

`input_v2/` contains deliberately small synthetic-only canonical CSV tables, a manifest and a generation report. There are no real records or contact details. Synthetic / Simulated Data — Not Actual Store Sales. `data_kind: synthetic`.

Historical recipe, generator v2.0.1: `GenerationConfig(profile="ordinary_commerce", size="tiny", seed=42, start_date=date(2024, 1, 1), end_date=date(2024, 1, 3))`, passed to `bale_ml.synthetic.generate_bundle`. The text entries preserve those validated ZIP payloads; their checksums are in the fixture manifest. Current generator v2.0.2 extends normal offerings beyond the observation cutoff for future forecasts, so its new manifests/offering bytes differ. This old three-day fixture intentionally remains a backward-compatible historical input, not a forecasting example. The actual creation receipt is an ignored artifact, outside canonical data. Tests reconstruct an in-memory input ZIP from these text files and verify hashes/integrity.

This three-day fixture tests serialization and input contracts only. It cannot train an evaluated forecasting model or validate seasons. Larger 90-day and multi-year ZIPs are generated under `artifacts/inputs/` and are intentionally not version-controlled. No research or website result fixture exists yet.
