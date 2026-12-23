"""Retrieve missing fixture identities via the read API, no post-match features."""

from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import json
from clv_broad import BASE


def get(mid):
    path = BASE / "gaps" / (mid.split(":")[1] + ".json")
    if path.exists():
        return
    url = "https://ullebets-prod-preview.vercel.app/api/v1/matches/" + mid.replace(":", "%3A")
    with urlopen(url, timeout=60) as response:
        doc = json.load(response)
    if doc["match"]["matchKey"] != mid:
        raise ValueError("Wrong fixture")
    fields = {k: doc["match"][k] for k in ("matchKey", "startTime", "leagueKey")}
    fields["offers"] = sorted(
        {
            (x["offerKey"], x["eventId"])
            for x in doc["marketOffers"]
            if x["sourceProvider"] == "kambi"
        }
    )
    fields["checkpoints"] = sorted(
        {x["capturedAt"] for x in doc["checkpoints"] if not x["invalidForModel"]}
    )
    fields["quotes"] = [
        [x[k] for k in ("statKey", "scope", "period", "line", "direction", "capturedAt", "odds")]
        for x in doc["forecastHistory"]
        if x["modelId"] == "ml:ev_scope_interaction_recency45_asof_capped_v6_shadow"
    ]
    with path.open("x") as f:
        json.dump(fields, f, sort_keys=True)


if __name__ == "__main__":
    (BASE / "gaps").mkdir(exist_ok=True)
    ids = {x["match_key"] for x in json.loads((BASE / "market_snapshots.json").read_bytes())}
    scores = json.loads((BASE / "rebuilt_81/input.json").read_bytes())["prices"]
    missing = sorted({x["match_key"] for x in scores} - ids)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(get, missing))
    print("extra identities", len(missing))
