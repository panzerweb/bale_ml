"""Verify the actual notebook handoff and browser download, not just rendered cards."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from bale_ml.exports import validate_website_bundle, validate_research_bundle


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parents[1]
    notebook = json.loads((root/'Bale_Product_Demand_Forecasting_v2.ipynb').read_text(encoding='utf-8'))
    source = root/'artifacts/colab/bale_ml_source.zip'
    pin = notebook['metadata']['bale_source_sha256']
    assert digest(source) == pin
    with zipfile.ZipFile(source) as z:
        assert 'src/bale_ml/geography/panabo.geojson' in z.namelist()
        assert 'src/bale_ml/geography/SOURCE_LICENSE.txt' in z.namelist()
    assert (root/'artifacts/colab/Bale_Product_Demand_Forecasting_v2.ipynb').read_bytes() == (root/'Bale_Product_Demand_Forecasting_v2.ipynb').read_bytes()
    work = root/'artifacts/so_revision_notebook_final'
    executed = json.loads((work/'executed.ipynb').read_text(encoding='utf-8'))
    code = [c for c in executed['cells'] if c['cell_type'] == 'code']
    assert code and all(c['execution_count'] is not None for c in code)
    assert not any(o.get('output_type') == 'error' for c in code for o in c.get('outputs', []))
    assert executed['metadata']['bale_source_sha256'] == pin
    output = next(work.rglob('website_demo_bundle.zip'))
    notebook_run = validate_website_bundle(output)
    validate_research_bundle(output.with_name('research_bundle.zip'))
    fixture = root/'fixtures/exports/store_intelligence_bundle.zip'
    checked = validate_website_bundle(fixture)
    assert fixture.read_bytes() == (root/'website/public/examples/store_intelligence_bundle.zip').read_bytes()
    for name in ('website_demo_bundle.zip', 'ordinary_commerce_bundle.zip'):
        assert validate_website_bundle(root/'fixtures/exports'/name)['manifest']['schema_version'] == '1.0.0'
    assert (root/'fixtures/exports/website_demo_bundle.zip').read_bytes() == (root/'website/public/examples/website_demo_bundle.zip').read_bytes()
    # Validate the actual browser's filtered CSV against independently grouped rows.
    downloaded = list((root/'website/test-results').rglob('buyer-sales.csv'))
    assert len(downloaded) == 1, 'Run the browser tests first'
    with downloaded[0].open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert rows
    selected = rows[0]
    store, product = selected['filter_store_id'], selected['filter_product']
    pid, vid = product.split('|')
    buyer = checked['data']['insights/buyer_sales.json']
    names = {r['area_id']: r['barangay'] for r in checked['data']['demo/catalog.json']['areas']}
    expected = {}
    for row in buyer:
        if row['store_id'] == store and row['task_scope'] == 'store_product' and row['product_id'] == pid and row['variant_id'] == vid and selected['filter_start'] <= row['date'] <= selected['filter_end']:
            label = names.get(row['buyer_area_id'], 'Unknown delivery area')
            values = expected.setdefault(label, [0., 0])
            values[0] += row['recorded_units']
            values[1] += row['completed_orders']
    assert len(rows) == len(expected)
    for row in rows:
        assert row['run_id'] == checked['manifest']['run_id'] and row['data_kind'] == 'synthetic'
        assert [float(row['recorded_units']), int(row['completed_orders'])] == expected[row['barangay']]
    screenshot = next((root/'website/test-results').rglob('buyer-map-mobile.png'))
    assert screenshot.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
    preserved = ['Bale_Backend_Demo_Colab.ipynb', 'fixtures/input_v2', 'fixtures/exports/website_demo_bundle.zip', 'fixtures/exports/ordinary_commerce_bundle.zip', 'website/public/examples/website_demo_bundle.zip']
    diff = subprocess.run(['git', '-c', f'safe.directory={root.as_posix()}', 'diff', '--name-only', '--', *preserved], cwd=root, capture_output=True, text=True, check=True)
    assert not diff.stdout.strip(), 'Original fixtures/legacy notebook changed'
    summary = dict(source_sha256=pin, notebook_code_cells=len(code), notebook_bundle=str(output.relative_to(root)),
        notebook_run_id=notebook_run['manifest']['run_id'], notebook_bundle_sha256=digest(output),
        fixture_run_id=checked['manifest']['run_id'], fixture_sha256=digest(fixture),
        historical_rows=len(checked['data']['insights/store_history.json']['daily_sales']),
        seasonal_rows=len(checked['data']['insights/store_history.json']['seasonal_sales']),
        buyer_rows=len(buyer), verified_csv_rows=len(rows), public_boundary_features=len(checked['data']['geographic/buyer_areas.geojson']['features']),
        selected_models=notebook_run['data']['experiment_summary.json']['selected_models'],
        google_hosted_colab='NOT VERIFIED; fresh local kernel used existing pinned dependencies')
    target = root/'artifacts/store_owner_revision_verification.json'
    target.write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
