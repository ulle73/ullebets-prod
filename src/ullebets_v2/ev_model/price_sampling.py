"""116. Classify already fixed predictions against the complete observation history."""
import numpy as np

IDENTITY = ["match_key", "stat", "scope"]


def classify(frame, universe):
    if (frame.key.duplicated().any() or universe.key.duplicated().any()
            or not (frame.observed <= frame.decision).all() or not (frame.decision < frame.start).all()):
        raise ValueError("Invalid observation history")
    first = universe.observed == universe.groupby(IDENTITY)["observed"].transform("min")
    opening = universe.loc[first, IDENTITY + ["observed"]]
    clocks = opening.groupby(IDENTITY)["observed"].agg(["min", "size"]).reset_index()
    keys = IDENTITY + ["key", "observed", "start"]
    if len(frame[keys].merge(universe[keys], on=keys, validate="one_to_one")) != len(frame):
        raise ValueError("Missing or altered observation")
    tagged = frame.merge(clocks, on=IDENTITY, how="left", validate="many_to_one")
    tagged["lead_minutes"] = (tagged.start - tagged.decision) / 60
    tagged["sample"] = np.select(
        [tagged.lead_minutes <= 15, tagged.observed != tagged["min"], tagged["size"] != 1],
        ["late", "repeat", "ambiguous"], default="opening")
    return tagged.drop(columns=["min", "size"])


def opening_summary(frame):
    graded = frame[(frame["sample"] == "opening") & frame.y.notna()]
    fixtures = graded.groupby("match_key")[["lead_minutes", "y", "price"]].mean()
    return dict(observations=len(graded), fixtures=len(fixtures),
                median_lead_minutes=fixtures.lead_minutes.median() if len(fixtures) else None,
                over_rate=fixtures.y.mean() if len(fixtures) else None,
                price=fixtures.price.mean() if len(fixtures) else None)


def attribution(picks):
    win = picks.y.where(picks.side == "over", 1 - picks.y)
    frame = picks.assign(units=win * picks.taken - 1)
    if frame.match_key.duplicated().any() or frame.stat.nunique() != 1:
        raise ValueError("Expected fixed choices on distinct matches")
    return frame.groupby("sample").agg(choices=("key", "size"), graded=("units", "count"),
                                       units=("units", "sum"), closes=("clv", "count")).to_dict("index")
