"""Capture the full-time total and handicap markets for corner distributions."""
from capture_goal_context import ROOT, capture_context
from ullebets_v2.ev_model.corner_distribution import TOTAL, HANDICAP

FOLDER = ROOT / "data/v2/research_094"

if __name__ == "__main__":
    capture_context(FOLDER, [TOTAL, HANDICAP])
