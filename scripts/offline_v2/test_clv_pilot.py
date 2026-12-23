"""Regression checks against the frozen historical pilot. No database access."""
import copy
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from clv_pilot import (CLOSE, DECISION, PIN, grade, json, prepare, select,
                       excluded_snapshot_keys)


@unittest.skipUnless(PIN.exists(), "Fetch the pinned CLV pilot first")
class PilotTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(PIN.read_bytes())

    def test_blind(self):
        self.assertEqual(len(excluded_snapshot_keys()), 2110)
        matches = picks = eligible = 0
        for mid, (ko, rows) in self.data.items():
            choices, by = prepare(mid, ko, rows)
            blind = [r[:-1] + [None] for r in rows if r[0] != CLOSE]
            self.assertEqual(choices, prepare(mid, ko, blind)[0])
            eligible += len(choices)
            if not choices:
                continue
            matches += 1
            for rule in next(iter(choices.values()))[0]:
                keys = select(choices, rule)
                self.assertEqual(len({k[:-1] for k in keys}), 2)
            for k in select(choices, "reversal"):
                self.assertIsNotNone(grade(k, choices, by))
                picks += 1
        self.assertEqual((matches, eligible, picks), (20, 354, 40))

    def test_strict_close(self):
        for mid, (ko, rows) in self.data.items():
            choices, by = prepare(mid, ko, rows)
            if not choices:
                continue
            k = select(choices, "reversal")[0]
            modified = copy.deepcopy(by)
            modified.pop((CLOSE, k))
            self.assertIsNone(grade(k, choices, modified))
            row = by[CLOSE, k]["V6"]
            by[CLOSE, k]["V6"] = (choices[k][2].isoformat(), *row[1:])
            self.assertIsNone(grade(k, choices, by))
            by[CLOSE, k]["V6"] = (*row[:2], row[2]+0.01, *row[3:])
            self.assertIsNone(grade(k, choices, by))
            with self.assertRaises(ValueError):
                prepare(mid, ko, rows+[next(r for r in rows if r[0] == DECISION)])
            return
        self.fail("No pilot fixtures")


if __name__ == "__main__":
    unittest.main()
