"""105. Capture supplementary stats on exact 091 receipts, read only."""
from capture_pressure import ROOT, capture
from ullebets_v2.ev_model.style_matchup import extract

FOLDER = ROOT / "data/v2/research_105"
FILE = FOLDER / "style.json"


if __name__ == "__main__":
    capture(FILE, extract)
