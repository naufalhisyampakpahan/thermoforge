"""Exercise the actual Streamlit app, not a separate calculation replica."""

import json
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def chart_spec(chart):
    # Streamlit 1.30 nests the Plotly spec in the figure message;
    # newer versions moved the same JSON field to the chart message.
    proto = chart.proto
    return json.loads(proto.spec if hasattr(proto, "spec") else proto.figure.spec)


class UtilitySensitivityDashboardTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=30).run()

    def assert_sensitivity(self, selected, currency="USD", hot=8.0, cold=1.5, hours=8000.0):
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)
        charts = [chart_spec(chart) for chart in self.app.get("plotly_chart")]
        self.assertEqual(len(charts), 3)
        self.assertEqual(
            [trace["name"] for trace in charts[1]["data"]], ["Hot utility", "Cold utility"]
        )
        figure = charts[2]
        self.assertEqual(
            figure["layout"]["yaxis"]["title"]["text"], f"Annual utility cost ({currency}/year)"
        )
        trace = figure["data"][0]
        candidates = sorted({5.0, 10.0, 15.0, 20.0, 25.0, 30.0, float(selected)})
        self.assertEqual(trace["x"], candidates)
        self.assertEqual(trace["marker"]["symbol"].count("diamond"), 1)
        self.assertEqual(trace["marker"]["symbol"][candidates.index(selected)], "diamond")

        cost_column = f"Utility cost ({currency}/year)"
        table = next(
            df.value for df in self.app.dataframe if cost_column in df.value.columns
        )
        self.assertEqual(table["ΔTmin (°C)"].tolist(), candidates)
        self.assertEqual(table.loc[table["Selected"] == "Yes", "ΔTmin (°C)"].tolist(), [selected])
        self.assertEqual(len(trace["y"]), len(table))
        for value, row in zip(trace["y"], table.to_dict("records")):
            expected = (
                row["Hot utility (kW)"] * hot + row["Cold utility (kW)"] * cold
            ) * hours * 0.0036
            self.assertAlmostEqual(value, expected)
            self.assertAlmostEqual(row[cost_column], value)
        metric = next(
            m.value for m in self.app.metric if m.label == f"Annual utility cost ({currency}/year)"
        )
        self.assertEqual(metric, f"{trace['y'][candidates.index(selected)]:,.2f}")
        self.assertTrue(any("not necessarily the best" in c.value for c in self.app.caption))
        return table

    def test_default_example(self):
        table = self.assert_sensitivity(10.0)
        row = table.loc[table["Selected"] == "Yes"].iloc[0]
        self.assertAlmostEqual(row["Hot utility (kW)"], 0.0)
        self.assertAlmostEqual(row["Cold utility (kW)"], 99.0)
        self.assertAlmostEqual(row["Utility cost (USD/year)"], 4276.8)
        self.assertAlmostEqual(table.iloc[-1]["Utility cost (USD/year)"], 8380.8)

    def test_selected_grid_and_off_grid_values(self):
        for selected in (2.0, 13.0, 25.0, 40.0):
            with self.subTest(selected=selected):
                self.app.slider[0].set_value(selected).run()
                self.assert_sensitivity(selected)

    def test_nonfinite_sensitivity_stops_before_publishing_results(self):
        # The example's selected 10 °C point needs no hot utility, but higher
        # approach candidates do. An overflowing candidate must not appear
        # as a gap or a zero in an otherwise valid-looking chart.
        self.app.number_input[0].set_value(1e308).run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any("finite" in error.value.lower() for error in self.app.error))
        self.assertFalse(self.app.metric)
        self.assertFalse(self.app.get("plotly_chart"))
        self.app.number_input[0].set_value(8.0).run()
        self.assert_sensitivity(10.0)

    def test_price_hours_and_currency_refresh_without_changing_utility_targets(self):
        baseline = self.assert_sensitivity(10.0)
        self.app.number_input[0].set_value(11.0)
        self.app.number_input[1].set_value(3.0)
        self.app.number_input[2].set_value(4000.0)
        self.app.text_input[0].set_value("eur")
        self.app.run()
        changed = self.assert_sensitivity(10.0, currency="EUR", hot=11.0, cold=3.0, hours=4000.0)
        for column in ("Hot utility (kW)", "Cold utility (kW)"):
            self.assertEqual(baseline[column].tolist(), changed[column].tolist())
        self.assertNotEqual(
            baseline["Utility cost (USD/year)"].tolist(), changed["Utility cost (EUR/year)"].tolist()
        )
        self.app.number_input[2].set_value(0.0).run()
        zero_hours = self.assert_sensitivity(10.0, currency="EUR", hot=11.0, cold=3.0, hours=0.0)
        self.assertTrue((zero_hours["Utility cost (EUR/year)"] == 0).all())


if __name__ == "__main__":
    unittest.main()
