"""132. Reweight prior fixture lists to common opponents and roles."""
from run_conditional_dispersion import ROOT, run
from ullebets_v2.ev_model.common_opponents import replay


def support(frame):
    common = frame[frame.overlap > 0]
    return dict(prices=len(common), matches=common.match_key.nunique(), total=len(frame))


if __name__ == "__main__":
    run(ROOT / "data/v2/research_132", replay, support=support)
