"""Generate, train and export a genuine multi-year, small-catalog SO example."""
import argparse
from datetime import date, datetime
import hashlib
from pathlib import Path
import shutil

from bale_ml.synthetic import GenerationConfig, generate_bundle
from bale_ml.ingestion.input_bundle import validate_input_bundle
from bale_ml.contracts import ExperimentConfig
from bale_ml.forecasting.schedule import TrainingSettings
from bale_ml.pipeline import prepare_data, run_experiment
from bale_ml.exports import export_bundles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New ignored artifact directory')
    parser.add_argument('--fixture', type=Path, help='Optional NEW sanitized fixture path')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = args.output/'input.zip'
    generate_bundle(GenerationConfig(profile='seasonal_behavior', size='tiny', start_date=date(2024, 1, 1)), source)
    bundle = validate_input_bundle(source)
    config = ExperimentConfig(issue_time=datetime.fromisoformat('2026-11-30T23:59:59+08:00'))
    prepared = prepare_data(config, bundle)
    result = run_experiment(config, bundle, settings=TrainingSettings(trees=4, threads=1, max_training_origins=3), progress=print)
    exports = export_bundles(result, bundle, prepared, args.output/'exports')
    if args.fixture:
        if args.fixture.exists():
            raise FileExistsError('Preserve previous fixture; select a new path')
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(exports.website, args.fixture)
    print(exports.website, exports.website.stat().st_size, hashlib.sha256(exports.website.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
