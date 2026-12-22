"""102. Inventory two-sided totals and full-time shot criteria at the 081 receipts."""
from capture_goal_context import ROOT, capture_context

FOLDER = ROOT / "data/v2/research_102"
CRITERIA = [1004544389, 1004544390, 1004544391, 1002035667, 1002035671, 1002035672, 2100121908]


if __name__ == "__main__":
    capture_context(FOLDER, CRITERIA, inventory_totals=True)
