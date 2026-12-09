"""Utility operating-cost estimates and minimum-approach sensitivity."""

from dataclasses import dataclass
import math
from typing import Iterable

from .models import ProcessStream
from .pinch import PinchResult, analyze_pinch

KWH_TO_GJ = 0.0036


@dataclass(frozen=True, slots=True)
class UtilityPrices:
    """User-supplied prices in currency per GJ of utility energy."""

    hot_per_gj: float
    cold_per_gj: float
    operating_hours_per_year: float = 8000.0
    currency: str = "USD"

    def __post_init__(self) -> None:
        for name, value in (
            ("Hot utility price", self.hot_per_gj),
            ("Cold utility price", self.cold_per_gj),
            ("Annual operating hours", self.operating_hours_per_year),
        ):
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be a finite, non-negative number.")
        if self.operating_hours_per_year > 8784:
            raise ValueError("Annual operating hours cannot exceed 8784.")
        if not isinstance(self.currency, str) or not self.currency.strip():
            raise ValueError("Currency label must be a non-empty string.")


@dataclass(frozen=True, slots=True)
class UtilityCost:
    """Annual utility use and corresponding variable operating costs."""

    hot_energy_gj_per_year: float
    cold_energy_gj_per_year: float
    hot_cost_per_year: float
    cold_cost_per_year: float
    total_cost_per_year: float
    currency: str


def estimate_annual_utility_cost(
    result: PinchResult,
    prices: UtilityPrices,
) -> UtilityCost:
    """Estimate annual variable utility cost; excludes capital and fixed costs."""
    if not isinstance(result, PinchResult):
        raise TypeError("result must be a PinchResult.")
    if not isinstance(prices, UtilityPrices):
        raise TypeError("prices must be a UtilityPrices instance.")
    hot_energy = result.hot_utility_kw * prices.operating_hours_per_year * KWH_TO_GJ
    cold_energy = result.cold_utility_kw * prices.operating_hours_per_year * KWH_TO_GJ
    hot_cost = hot_energy * prices.hot_per_gj
    cold_cost = cold_energy * prices.cold_per_gj
    total_cost = hot_cost + cold_cost
    # Finite inputs can still overflow during annualization or cost aggregation.
    for name, value in (
        ("Annual hot utility energy", hot_energy),
        ("Annual cold utility energy", cold_energy),
        ("Annual hot utility cost", hot_cost),
        ("Annual cold utility cost", cold_cost),
        ("Total annual utility cost", total_cost),
    ):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite; reduce utility targets, hours, or prices.")
    return UtilityCost(
        hot_energy_gj_per_year=hot_energy,
        cold_energy_gj_per_year=cold_energy,
        hot_cost_per_year=hot_cost,
        cold_cost_per_year=cold_cost,
        total_cost_per_year=total_cost,
        currency=prices.currency,
    )


def sensitivity_by_dt_min(
    streams: Iterable[ProcessStream],
    dt_min_values_c: Iterable[float],
    prices: UtilityPrices,
) -> list[dict[str, float]]:
    """Return utility targets and annual costs across candidate ΔTmin values."""
    values = tuple(dt_min_values_c)
    if not values:
        raise ValueError("At least one minimum approach temperature is required.")
    stream_set = tuple(streams)
    rows = []
    for dt_min in values:
        result = analyze_pinch(stream_set, dt_min)
        cost = estimate_annual_utility_cost(result, prices)
        rows.append(
            {
                "dt_min_c": result.dt_min_c,
                "hot_utility_kw": result.hot_utility_kw,
                "cold_utility_kw": result.cold_utility_kw,
                "annual_utility_cost": cost.total_cost_per_year,
            }
        )
    return rows
