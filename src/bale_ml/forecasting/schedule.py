"""Predeclared chronological issue dates; the final week never selects a model."""

from dataclasses import dataclass
from datetime import date, timedelta
import numpy as np


@dataclass(frozen=True, slots=True)
class TrainingSettings:
    trees: int = 64
    threads: int = 2
    validation_folds: int = 2
    max_training_origins: int = 12
    origin_stride_days: int = 7
    minimum_history_days: int = 14

    def __post_init__(self):
        for name in ("trees", "threads", "validation_folds", "max_training_origins", "origin_stride_days", "minimum_history_days"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.validation_folds < 2 or self.max_training_origins < 2 or self.minimum_history_days > 28:
            raise ValueError("Need >=2 validation folds/training origins and <=28 minimum historical days")


def issue_schedule(start: date, cutoff: date, settings: TrainingSettings) -> dict:
    if (cutoff-start).days+1 < 84:
        raise ValueError("At least 84 calendar dates are needed for this evaluated workflow")
    test = cutoff-timedelta(days=7)
    validation = [test-timedelta(days=7*n) for n in range(settings.validation_folds, 0, -1)]
    earliest = start+timedelta(days=27)
    latest_train = validation[0]-timedelta(days=7)
    candidates = [earliest+timedelta(days=n) for n in range(0, max(0, (latest_train-earliest).days)+1, settings.origin_stride_days)]
    if len(candidates) < 2:
        raise ValueError("Not enough earlier issues for the requested validation plan")
    if len(candidates) > settings.max_training_origins:
        candidates = [candidates[i] for i in np.linspace(0, len(candidates)-1, settings.max_training_origins, dtype=int)]
    return dict(training_origins=candidates, validation_issues=validation, test_issue=test,
        final_issue=cutoff, test_start=test+timedelta(days=1), test_end=cutoff)
