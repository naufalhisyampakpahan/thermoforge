"""Command-line pinch-analysis report from a process-stream CSV."""

import argparse
import csv
import json
from pathlib import Path

from .economics import UtilityPrices, estimate_annual_utility_cost
from .models import ProcessStream, StreamKind
from .pinch import analyze_pinch


REQUIRED_COLUMNS = {"name", "kind", "supply_c", "target_c", "cp_kw_per_k"}


def read_streams(path: str | Path) -> list[ProcessStream]:
    """Read and validate the documented CSV stream format."""
    source = Path(path)
    with source.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        columns = set(reader.fieldnames or ())
        missing = REQUIRED_COLUMNS - columns
        if missing:
            raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}")
        streams = []
        for line_number, row in enumerate(reader, start=2):
            try:
                kind_value = row["kind"]
                if not isinstance(kind_value, str):
                    raise ValueError("stream kind is missing.")
                streams.append(
                    ProcessStream(
                        name=row["name"],
                        kind=StreamKind(kind_value.strip().lower()),
                        supply_c=float(row["supply_c"]),
                        target_c=float(row["target_c"]),
                        cp_kw_per_k=float(row["cp_kw_per_k"]),
                    )
                )
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid stream data at CSV line {line_number}: {error}") from error
    if not streams:
        raise ValueError("CSV contains no process streams.")
    return streams


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Calculate pinch utility targets for constant-CP process streams."
    )
    parser.add_argument("csv_file", type=Path, help="Path to a stream CSV file.")
    parser.add_argument("--dt-min", type=float, default=10.0, help="Minimum approach temperature in °C.")
    parser.add_argument("--hot-price", type=float, default=8.0, help="Hot utility price per GJ.")
    parser.add_argument("--cold-price", type=float, default=1.5, help="Cold utility price per GJ.")
    parser.add_argument("--hours", type=float, default=8000.0, help="Operating hours per year.")
    parser.add_argument("--currency", default="USD", help="Currency label for the utility-price inputs.")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        streams = read_streams(args.csv_file)
        result = analyze_pinch(streams, args.dt_min)
        prices = UtilityPrices(
            hot_per_gj=args.hot_price,
            cold_per_gj=args.cold_price,
            operating_hours_per_year=args.hours,
            currency=args.currency,
        )
        cost = estimate_annual_utility_cost(result, prices)
    except (OSError, ValueError, TypeError) as error:
        build_parser().error(str(error))

    report = {
        "stream_count": len(streams),
        "dt_min_c": result.dt_min_c,
        "hot_utility_kw": result.hot_utility_kw,
        "cold_utility_kw": result.cold_utility_kw,
        "total_hot_process_duty_kw": result.total_hot_duty_kw,
        "total_cold_process_duty_kw": result.total_cold_duty_kw,
        "pinch_points": [
            {"shifted_c": point.shifted_c, "hot_c": point.hot_c, "cold_c": point.cold_c}
            for point in result.pinch_points
        ],
        "annual_hot_utility_gj": cost.hot_energy_gj_per_year,
        "annual_cold_utility_gj": cost.cold_energy_gj_per_year,
        "annual_utility_cost": cost.total_cost_per_year,
        "currency": cost.currency,
        "warning": "Utility targeting only; not heat-exchanger-network synthesis or process design.",
    }
    if args.json:
        try:
            # Serialize completely before printing so invalid numbers emit no partial report.
            output = json.dumps(report, indent=2, allow_nan=False)
        except ValueError as error:
            build_parser().error(f"Cannot write JSON report: {error}")
        print(output)
    else:
        print("THERMOFORGE | PINCH UTILITY TARGETS")
        print(f"Streams: {report['stream_count']} | DTmin: {result.dt_min_c:.2f} deg C")
        print(f"Minimum hot utility:  {result.hot_utility_kw:,.2f} kW")
        print(f"Minimum cold utility: {result.cold_utility_kw:,.2f} kW")
        print(f"Annual utility cost:  {cost.currency} {cost.total_cost_per_year:,.2f}")
        if result.pinch_points:
            print("Pinch pairs (hot/cold):")
            for point in result.pinch_points:
                print(f"  {point.hot_c:.2f} °C / {point.cold_c:.2f} °C")
        else:
            print("Pinch pairs: none at internal cascade boundaries")
        print(f"Note: {report['warning']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
