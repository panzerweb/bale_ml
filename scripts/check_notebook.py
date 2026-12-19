"""Fresh local kernel verification; never represents a remotely executed Colab run."""
import argparse
import os
from pathlib import Path
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("artifacts/colab/bale_ml_source.zip"))
    parser.add_argument("--work", type=Path, required=True, help="New directory, preserves previous checks")
    parser.add_argument("--install", action="store_true", help="Also install pinned dependencies; otherwise checks existing versions")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    os.environ["BALE_SOURCE_ZIP"] = str(args.source.resolve())
    os.environ["BALE_SOURCE_ROOT"] = str(work/"source")
    os.environ["BALE_SKIP_INSTALL"] = "0" if args.install else "1"
    for name, folder in (("IPYTHONDIR", "ipython"), ("JUPYTER_CONFIG_DIR", "config"), ("JUPYTER_DATA_DIR", "data"), ("JUPYTER_RUNTIME_DIR", "runtime")):
        directory = work/"jupyter"/folder
        directory.mkdir(parents=True)
        os.environ[name] = str(directory)
    if sys.platform == "win32":
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    import nbformat
    from nbclient import NotebookClient
    notebook = nbformat.read(root/"Bale_Product_Demand_Forecasting_v2.ipynb", as_version=4)
    client = NotebookClient(notebook, timeout=1200, kernel_name="python3", resources={"metadata": {"path": str(work)}})
    try:
        client.execute()
    finally:
        nbformat.write(notebook, work/"executed.ipynb")
    print(f"PASS: {sum(c.cell_type == 'code' for c in notebook.cells)} code cells in a fresh local kernel; dependency installation {'enabled' if args.install else 'skipped (existing pinned environment)'}")
    print(f"Executed evidence and generated exports: {work}")

if __name__ == "__main__":
    main()
