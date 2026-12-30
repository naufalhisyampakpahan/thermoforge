# ThermoForge

**Pinch analysis and utility-cost screening for process heat integration.**

ThermoForge is an educational engineering workbench for exploring how a minimum approach temperature changes hot- and cold-utility targets. It includes a tested Python package, a Streamlit dashboard, a command-line report, an example stream dataset, and a utility-cost sensitivity study.

> **Model boundary:** ThermoForge calculates pinch-based utility targets for constant-heat-capacity streams. It does not synthesize or optimize a heat-exchanger network, size equipment, predict real plant performance, or provide process-safety recommendations. Results are screening estimates and require qualified engineering review before any real-world use.

## What it does

- Validates hot and cold process-stream data with explicit units.
- Shifts stream temperatures by half of the user-selected minimum approach temperature.
- Builds the heat cascade and reports minimum hot- and cold-utility targets.
- Identifies zero-cascade pinch intervals and reports shifted hot/cold pinch temperatures.
- Estimates annual utility operating cost from user-provided utility prices and operating hours.
- Compares target utilities and annual utility cost over a range of minimum approach temperatures.
- Provides a browser dashboard and a CSV-driven command-line interface.

## Example result

The included dataset is illustrative and is not based on plant or academic experimental data. With the example stream set and a 10 °C minimum approach temperature, run the CLI to calculate the targets:

```console
python -m pip install -e ".[dev]"
python -m thermoforge.cli data/example_streams.csv --dt-min 10
```

Launch the interactive dashboard:

```console
streamlit run streamlit_app.py
```

The dashboard plots hot and cold utility targets in kW separately from annual
utility cost (in the selected currency per year). The dotted reference line and
diamond on the cost plot identify the current ΔTmin, including selections
between or outside the regular 5–30 °C grid. Expand **Compare sensitivity
values** for the underlying numbers. Changes to utility prices or operating
hours update the cost plot without changing the heat cascade. The comparison
excludes CAPEX and is not an economic optimum or network-design recommendation.
The currency label does not convert prices: enter both prices in the same
currency per GJ. Launch from the repository root to use the supplied Streamlit
theme, which keeps the dashboard text and charts legible.

Or run the test suite:

```console
python -m unittest discover -s tests -v
```

## Stream data format

The CSV requires the columns below. Temperatures are in °C and heat-capacity flow rates are in kW/K.

| Column | Meaning |
| --- | --- |
| `name` | Unique stream label |
| `kind` | `hot` or `cold` |
| `supply_c` | Hot-stream inlet or cold-stream inlet temperature |
| `target_c` | Hot-stream outlet or cold-stream outlet target temperature |
| `cp_kw_per_k` | Constant stream heat-capacity flow rate, kW/K |

Hot streams must cool (`supply_c > target_c`); cold streams must heat (`supply_c < target_c`). Heat-capacity flow rates must be positive.

## Engineering method and assumptions

For a selected minimum approach temperature, `ΔTmin`, hot-stream temperatures are shifted down by `ΔTmin / 2`, while cold-stream temperatures are shifted up by the same amount. Between each adjacent shifted-temperature boundary, the net interval heat is:

```text
ΔHinterval = (Σ CP_hot - Σ CP_cold) × ΔTinterval
```

The heat cascade starts at zero. The hot-utility target is the amount required to lift its minimum cumulative value to zero; the adjusted cascade's final value is the cold-utility target. Internal zero boundaries indicate pinch locations in the shifted-temperature cascade.

The model assumes steady state, constant heat-capacity flow rates, no heat loss, and a single specified minimum approach temperature. Utility prices, operating hours, and currency are scenario inputs; they are not vendor quotes or a project cost estimate. Cost results represent utility operating cost only and exclude capital, maintenance, taxes, emissions, and utility-system constraints.

## Project layout

```text
.
├── data/
│   └── example_streams.csv
├── src/thermoforge/
│   ├── economics.py
│   ├── models.py
│   ├── pinch.py
│   └── cli.py
├── tests/
├── streamlit_app.py
├── pyproject.toml
└── requirements.txt
```

## Development

Python 3.10 or later is required.

```console
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
streamlit run streamlit_app.py
```

## License

MIT. See [LICENSE](LICENSE).
