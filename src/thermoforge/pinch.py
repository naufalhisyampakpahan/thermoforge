"""Problem-table heat cascade for constant-CP pinch analysis."""

from dataclasses import dataclass
import math
from typing import Iterable

from .models import ProcessStream, StreamKind


@dataclass(frozen=True, slots=True)
class CascadeInterval:
    """Heat balance over one descending shifted-temperature interval."""

    upper_shifted_c: float
    lower_shifted_c: float
    hot_cp_kw_per_k: float
    cold_cp_kw_per_k: float
    net_heat_kw: float
    raw_cascade_kw: float
    adjusted_cascade_kw: float


@dataclass(frozen=True, slots=True)
class PinchPoint:
    """Actual hot- and cold-side temperatures at a shifted pinch boundary."""

    shifted_c: float
    hot_c: float
    cold_c: float


@dataclass(frozen=True, slots=True)
class PinchResult:
    """Utility targets and interval data from a pinch-analysis heat cascade."""

    dt_min_c: float
    hot_utility_kw: float
    cold_utility_kw: float
    total_hot_duty_kw: float
    total_cold_duty_kw: float
    pinch_points: tuple[PinchPoint, ...]
    intervals: tuple[CascadeInterval, ...]
    shifted_temperature_boundaries_c: tuple[float, ...]
    raw_cascade_boundaries_kw: tuple[float, ...]
    adjusted_cascade_boundaries_kw: tuple[float, ...]


def _validate_streams(streams: Iterable[ProcessStream]) -> tuple[ProcessStream, ...]:
    result = tuple(streams)
    if not result:
        raise ValueError("At least one process stream is required.")
    if any(not isinstance(stream, ProcessStream) for stream in result):
        raise TypeError("All entries must be ProcessStream instances.")
    if not any(stream.kind is StreamKind.HOT for stream in result):
        raise ValueError("At least one hot stream is required.")
    if not any(stream.kind is StreamKind.COLD for stream in result):
        raise ValueError("At least one cold stream is required.")
    # Normalize only the comparison key; keep the caller's display labels intact.
    names = [stream.name.strip().casefold() for stream in result]
    if len(set(names)) != len(names):
        raise ValueError("Stream names must be unique, ignoring case and surrounding whitespace.")
    return result


def analyze_pinch(streams: Iterable[ProcessStream], dt_min_c: float) -> PinchResult:
    """Calculate minimum utility targets using a shifted-temperature cascade.

    The hot utility is the magnitude of the minimum raw cumulative cascade
    value (if negative). The cold utility is the adjusted final cascade value.
    This is utility targeting, not heat-exchanger-network synthesis.
    """
    if not isinstance(dt_min_c, (int, float)) or not math.isfinite(dt_min_c) or dt_min_c <= 0:
        raise ValueError("Minimum approach temperature must be a finite value greater than zero.")
    streams = _validate_streams(streams)

    boundaries = sorted(
        {
            temperature
            for stream in streams
            for temperature in stream.shifted_temperatures(dt_min_c)
        },
        reverse=True,
    )
    if len(boundaries) < 2:
        raise ValueError("At least two distinct shifted-temperature boundaries are required.")

    raw_cascade = [0.0]
    interval_values: list[tuple[float, float, float, float, float]] = []
    for upper, lower in zip(boundaries, boundaries[1:]):
        midpoint = (upper + lower) / 2
        hot_cp = sum(
            stream.cp_kw_per_k
            for stream in streams
            if stream.kind is StreamKind.HOT
            and stream.shifted_temperatures(dt_min_c)[1] < midpoint
            < stream.shifted_temperatures(dt_min_c)[0]
        )
        cold_cp = sum(
            stream.cp_kw_per_k
            for stream in streams
            if stream.kind is StreamKind.COLD
            and stream.shifted_temperatures(dt_min_c)[0] < midpoint
            < stream.shifted_temperatures(dt_min_c)[1]
        )
        net_heat = (hot_cp - cold_cp) * (upper - lower)
        raw_cascade.append(raw_cascade[-1] + net_heat)
        interval_values.append((upper, lower, hot_cp, cold_cp, net_heat))

    hot_utility = max(0.0, -min(raw_cascade))
    adjusted_cascade = [value + hot_utility for value in raw_cascade]
    cold_utility = max(0.0, adjusted_cascade[-1])

    scale = max(1.0, sum(stream.heat_duty_kw for stream in streams))
    tolerance = scale * 1e-10
    pinch_points = tuple(
        PinchPoint(
            shifted_c=temperature,
            hot_c=temperature + dt_min_c / 2,
            cold_c=temperature - dt_min_c / 2,
        )
        for index, temperature in enumerate(boundaries)
        if 0 < index < len(boundaries) - 1
        and abs(adjusted_cascade[index]) <= tolerance
    )

    intervals = tuple(
        CascadeInterval(
            upper_shifted_c=upper,
            lower_shifted_c=lower,
            hot_cp_kw_per_k=hot_cp,
            cold_cp_kw_per_k=cold_cp,
            net_heat_kw=net_heat,
            raw_cascade_kw=raw_cascade[index + 1],
            adjusted_cascade_kw=adjusted_cascade[index + 1],
        )
        for index, (upper, lower, hot_cp, cold_cp, net_heat) in enumerate(interval_values)
    )
    return PinchResult(
        dt_min_c=float(dt_min_c),
        hot_utility_kw=hot_utility,
        cold_utility_kw=cold_utility,
        total_hot_duty_kw=sum(
            stream.heat_duty_kw for stream in streams if stream.kind is StreamKind.HOT
        ),
        total_cold_duty_kw=sum(
            stream.heat_duty_kw for stream in streams if stream.kind is StreamKind.COLD
        ),
        pinch_points=pinch_points,
        intervals=intervals,
        shifted_temperature_boundaries_c=tuple(boundaries),
        raw_cascade_boundaries_kw=tuple(raw_cascade),
        adjusted_cascade_boundaries_kw=tuple(adjusted_cascade),
    )
