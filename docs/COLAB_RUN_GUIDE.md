# Run in Google Colab

**Store Owner revision:** regenerate a matching notebook/source pair after changing package code: `python scripts/build_notebook.py`, then `python scripts/build_colab_source.py --update-notebook`. The verified source now includes the public map asset. Sections 19A–19D cover SO-01–SO-06; export is website version 2.0.0. Tiny defaults are functional checks; use multi-year history for annual comparisons. See [STORE_OWNER_REVISION.md](STORE_OWNER_REVISION.md). Actual Google-hosted execution must be verified independently.

Phase 5 supplies a notebook and matching reviewed source ZIP. No GitHub access or GPU is required.

1. Upload `Bale_Product_Demand_Forecasting_v2.ipynb` into Google Colab.
2. Select a CPU Python 3.12+ runtime. Choose **Run all**.
3. When prompted, upload `artifacts/colab/bale_ml_source.zip` shipped with that notebook. Its entire SHA-256 must match the notebook's embedded pin before any uploaded Python executes.
4. The setup first installs the local Python package with `constraints-colab.txt`, even if Colab already loaded another NumPy version. If setup then says dependencies are installed but old libraries remain in memory, choose **Runtime → Restart session**, then **Run all** and upload the same source ZIP. Do not choose disconnect/delete runtime: that removes the installed dependencies. A restart prompt after successful installation is expected once when preloaded libraries need replacement. Installation errors must be resolved before restarting; repeatedly restarting an uninstalled environment will not fix them.
5. Start with the default generated `seasonal_behavior`, `tiny`, seed 42 data. All three model families, baselines, scopes and eligible ablations run on CPU. Review cleaning, folds, errors, forecasts and refusals.
6. Download `research_bundle.zip` (private) and `website_demo_bundle.zip` (synthetic-only). Browser download prompts may need to be allowed twice. Local runs print paths instead.
7. To use another generated scenario, change `PROFILE`; to increase history, change `SIZE` to `standard`. To upload data instead, choose `INPUT_MODE = 'upload'` and supply one canonical `bale-ml-input-v2` ZIP. Adjust `ISSUE_TIME` to its intended cutoff. Re-run from configuration onward.

Do not upload unreviewed Python or model binaries. A changed source ZIP requires rebuilding the matching notebook pin: `.venv/Scripts/python scripts/build_colab_source.py --update-notebook`. The archive excludes the notebook to avoid a circular checksum. It also excludes Git, environments, private inputs, models and website dependencies. A checksum establishes correspondence with this reviewed release; it does not make arbitrary code safe.

Local headless verification can set `BALE_SOURCE_ZIP` and `BALE_SOURCE_ROOT`. `BALE_SKIP_INSTALL=1` is a test-only option requiring already-installed exact constraints; it does not verify a clean dependency installation. The verified source directory is asserted as the actual import origin.

Google Colab limits and runtime availability can vary; see the [official FAQ](https://research.google.com/colaboratory/faq.html). This repository's local fresh-kernel check is distinct from execution in Google's service. See the implementation report for what actually ran. The Phase 6 website importer/dashboard is a separate deliverable; ZIP generation does not imply browser import has been verified.
