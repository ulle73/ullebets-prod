"""Source-pinned tests. See docs/clv-comparison.md for local preparation."""
import copy
import sys
import unittest
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clv_controls import JS, compare
from clv_markets import OFFICIAL, STATS, closing_prices, decisions, evaluate, load
from clv_pilot import CLOSE, PIN, json


@unittest.skipUnless(PIN.exists() and JS.exists() and OFFICIAL.exists(), "Local CLV evidence needed")
class MarketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()
        cls.prices = closing_prices()
        cls.js = json.loads(JS.read_bytes())
        cls.pilot = json.loads(PIN.read_bytes())

    def test_blind_joint_selection(self):
        counts, records = decisions(self.data, STATS)
        self.assertEqual(list(counts.values()), [354, 57, 57])
        self.assertEqual(sum(counts.values()), len(self.prices))
        blind = copy.deepcopy(self.data)
        for group in blind.values():
            for _, rows in group.values():
                rows[:] = [r[:-1] + [None] for r in rows if r[0] != CLOSE]
        self.assertEqual(decisions(blind, STATS)[1], records)
        for rule, group in records.items():
            self.assertEqual(len(group), 20)
            for pair in group.values():
                self.assertEqual(len({(p[0], p[1][:-1]) for p in pair}), 2)

    def test_no_substitution_or_self_close(self):
        mid, pair = next(iter(decisions(self.data, STATS)[1]["reversal"].items()))
        stat, key, ready, price, _ = pair[0]
        bad = self.prices.copy()
        del bad[mid, stat, *key]
        with self.assertRaises(KeyError):
            evaluate(self.data, STATS, bad)
        bad[mid, stat, *key] = (ready, price)
        with self.assertRaises(ValueError):
            evaluate(self.data, STATS, bad)

    def test_js_controls(self):
        result = compare(self.pilot, self.js, self.prices)
        self.assertEqual(len(result), 29)
        self.assertTrue(all(sum(map(len, g.values())) == 40 for g in result.values()))
        for model in ("js:evPctLeagueAvg", "js:evPctOptaPlusLeagueAvg"):
            self.assertEqual({r[7] for r in self.js if r[0] == model}, {0})
            self.assertEqual(result[model], result["key_order"])
        self.assertAlmostEqual(mean(map(mean, result["reversal"].values())), 0.2608, places=4)

    def test_late_missing_or_duplicate_formula(self):
        late = self.js[0].copy()
        late[3] = late[4]
        for rows in ([late] + self.js[1:], self.js[1:], self.js + self.js[:1]):
            with self.assertRaises(ValueError):
                compare(self.pilot, rows, self.prices)


if __name__ == "__main__":
    unittest.main()
