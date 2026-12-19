"""Shared CPU experiment configuration, independent of notebook globals."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal


class TaskScope(StrEnum):
    AREA_CATEGORY = "area_category"
    STORE_CATEGORY = "store_category"
    STORE_PRODUCT = "store_product"


@dataclass(frozen=True, slots=True)
class ExperimentConfig:
    """Require an explicit knowledge cutoff; seven calendar days is the only horizon."""

    issue_time: datetime
    seed: int = 42
    horizon_days: Literal[7] = 7
    timezone: Literal["Asia/Manila"] = "Asia/Manila"
    scopes: tuple[TaskScope, ...] = tuple(TaskScope)
    output_dir: Path = Path("artifacts/runs")

    def __post_init__(self) -> None:
        if not isinstance(self.issue_time, datetime) or self.issue_time.utcoffset() is None:
            raise ValueError("issue_time must be a timezone-aware datetime")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an integer in [0, 2**32)")
        if type(self.horizon_days) is not int or self.horizon_days != 7:
            raise ValueError("Only the evaluated seven-day horizon is supported")
        if self.timezone != "Asia/Manila":
            raise ValueError("The source calendar timezone must be Asia/Manila")
        if (not isinstance(self.scopes, tuple) or not self.scopes
                or any(not isinstance(scope, TaskScope) for scope in self.scopes)
                or len(set(self.scopes)) != len(self.scopes)):
            raise ValueError("scopes must be a nonempty tuple of unique TaskScope values")
        object.__setattr__(self, "output_dir", Path(self.output_dir))
