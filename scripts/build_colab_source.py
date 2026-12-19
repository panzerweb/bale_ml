"""Create a reviewed source-only ZIP and optionally refresh the notebook's trust pin."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

from bale_ml.forecasting.engine import _source_provenance


def build_source(root: Path, output: Path, *, update_notebook=False):
    files = [root/name for name in ("pyproject.toml", "requirements-colab.txt", "constraints-colab.txt", "README.md")]
    files += [path for path in (root/"src/bale_ml").rglob("*") if path.is_file() and (path.suffix in {".py", ".typed", ".geojson"} or path.name == "SOURCE_LICENSE.txt")]
    files += [path for path in (root/"fixtures/input_v2").iterdir() if path.suffix in {".csv", ".json"}]
    files += [root/"docs"/name for name in ("COLAB_RUN_GUIDE.md", "DATASET_GENERATION_GUIDE.md", "DATA_PREPARATION_GUIDE.md", "TRAINING_AND_EVALUATION_GUIDE.md", "EXPORT_BUNDLES.md", "STORE_OWNER_REVISION.md")]
    payloads = {path.relative_to(root).as_posix(): path.read_bytes() for path in files}
    manifest = dict(bundle_type="bale_ml_trusted_source", schema_version="1.0.0", provenance=_source_provenance(),
        files={name: hashlib.sha256(content).hexdigest() for name, content in sorted(payloads.items())},
        excludes=[".git", ".codex", ".venv", "website", "node_modules", "private data", "models", "generated datasets/results", "notebook (avoids a circular fingerprint)"])
    payloads["source_manifest.json"] = (json.dumps(manifest, sort_keys=True, indent=2)+"\n").encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, content in sorted(payloads.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content, compresslevel=6)
    content = buffer.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(content)
    if update_notebook:
        notebook_path = root/"Bale_Product_Demand_Forecasting_v2.ipynb"
        notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
        notebook["metadata"]["bale_source_sha256"] = digest
        for cell in notebook["cells"]:
            if cell.get("id") == "trusted-source-bootstrap":
                source = "".join(cell["source"])
                import re
                source = re.sub(r'EXPECTED_SOURCE_SHA256 = "[a-zA-Z0-9_]+"', f'EXPECTED_SOURCE_SHA256 = "{digest}"', source)
                cell["source"] = source.splitlines(keepends=True)
        notebook_path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1)+"\n", encoding="utf-8")
        (output.parent/notebook_path.name).write_bytes(notebook_path.read_bytes())
    (output.parent/"SOURCE_SHA256.txt").write_text(f"{digest}  {output.name}\n", encoding="utf-8")
    return dict(output=str(output), sha256=digest, files=len(payloads))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/colab/bale_ml_source.zip"))
    parser.add_argument("--update-notebook", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build_source(Path(__file__).resolve().parents[1], args.output, update_notebook=args.update_notebook), indent=2))
