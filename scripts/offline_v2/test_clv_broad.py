"""Synthetic edge cases for historical decision and fallback semantics."""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clv_broad import KEY, clean, decisions, settle, split, pick


class Broad(unittest.TestCase):
    def rows(self, extra):
        rows = [("a", 1.5, 1000, 2.0, False), ("b", 2.5, 1000, 1.9, False)]
        return clean(
            pd.DataFrame(
                [
                    [
                        "V2",
                        "m",
                        "evt",
                        10000,
                        "cornerKicks",
                        "ALL",
                        scope,
                        line,
                        "over",
                        t,
                        odds,
                        flag,
                        "test",
                        t + 30,
                        0.5,
                    ]
                    for scope, line, t, odds, flag in rows + extra
                ],
                columns=KEY + ["time", "price", "official", "league", "created", "v6"],
            )
        )

    def test_latest_pre_kickoff_same_line_only(self):
        q = self.rows(
            [
                ("a", 1.5, 6000, 1.9, False),
                ("a", 1.5, 9000, 1.6, False),
                ("a", 1.5, 10000, 1.1, False),
                ("b", 3.5, 9999, 1.6, False),
            ]
        )
        a = settle(decisions(q, "prices"), q).set_index("scope")
        self.assertAlmostEqual(a.loc["a", "clv"], 25)
        self.assertEqual(a.loc["b", "kind"], "missing")
        self.assertEqual(a.loc["a", "kind"], "last")

    def test_official_first(self):
        q = self.rows([("a", 1.5, 9400, 2.5, True), ("a", 1.5, 9800, 1.6, False)])
        a = settle(decisions(q, "prices"), q).set_index("scope")
        self.assertAlmostEqual(a.loc["a", "clv"], -20)
        self.assertEqual(a.loc["a", "kind"], "official")

    def test_no_late_prediction_or_ambiguous_price(self):
        q = self.rows([("a", 1.5, 9400, 1.8, False), ("a", 1.5, 9400, 1.9, False)])
        self.assertTrue(settle(decisions(q, "v6"), q).clv.isna().all())
        q.loc[q.scope == "a", "created"] = 5000
        self.assertTrue(decisions(q, "v6").empty)

    def test_no_self_comparison(self):
        q = self.rows([("a", 1.5, 1030, 1.65, False)])
        self.assertTrue(settle(decisions(q, "v6"), q).clv.isna().all())

    def test_selection_does_not_depend_on_closes(self):
        before = self.rows([])
        after = self.rows([("a", 1.5, 9400, 1.25, True), ("b", 2.5, 9900, 3.8, False)])
        for rule in ("prices", "v6"):
            x, y = [decisions(q, rule) for q in (before, after)]
            pd.testing.assert_frame_equal(pick(x, x.price), pick(y, y.price))

    def test_day_split_embargo(self):
        a = pd.DataFrame({"start": [i * 86400 for i in range(100)], "mid": range(100)})
        a["time"] = a.start - 2 * 86400
        tr, va, te = split(a)
        self.assertTrue((tr.astype(int) + va + te <= 1).all())
        self.assertLess(a[tr].start.max() + 7200, a[va].time.min())
        self.assertLess(a[va].start.max() + 7200, a[te].time.min())


if __name__ == "__main__":
    unittest.main()
