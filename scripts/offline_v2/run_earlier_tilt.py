"""136. V1-only challenge for 134 with all fitting reset at the 113 split."""
import json

from threadpoolctl import threadpool_limits

from run_closing_transfer import ROOT, TARGETS, archive_inputs, universes
from ullebets_v2.ev_model.distribution_blend import DAY, forecast, replay, wide
from ullebets_v2.ev_model.earlier_season import partition, settle_history, summarize
from ullebets_v2.ev_model.ordinal_price import first_balanced

FOLDER = ROOT / "data/v2/research_136"
PRICE = ["key", "match_key", "home", "away", "start", "observed", "created", "stat", "period",
         "scope", "line", "odds", "under", "price"]


def challenge(archive, history, excluded):
    seed = first_balanced(history).reset_index(drop=True)
    seed = seed.assign(day=seed.observed // DAY * DAY, created=seed.observed,
                       key=seed.match_key + "|" + seed.stat + "|" + seed.scope)
    before, after = partition(archive, seed, excluded)
    if not set(seed.match_key) <= set(after.match_key) or seed.key.duplicated().any():
        raise ValueError("Invalid archive membership or opening")
    raw = forecast(seed[PRICE], before, after)
    labeled = raw.merge(seed[["key", "y"]], on="key", validate="one_to_one")
    predictions = replay(labeled.assign(available=labeled.start + 10800))
    if set(predictions) & {"closing_time", "closing_odds", "target", "close_under", "under_time"}:
        raise ValueError("Unexpected closing information")
    picks = {name: settle_history(predictions, seed, name) for name in ("control", "candidate")}
    result = summarize(predictions, picks, comparisons=len(TARGETS))
    losses, chosen = result["brier"], result["candidate"]
    result.update(training=int(raw.training_fixtures.iloc[0]), prior=len(before), later=len(after),
                  openings=len(seed), supported=len(raw),
                  median_share=predictions.groupby("day").share.first().median(),
                  direct_loss=(predictions.direct - predictions.y).pow(2).groupby(predictions.match_key).mean().mean())
    result["screen_passed"] = bool(
        result["fixtures"] >= 150 and losses["candidate"] < min(losses["price"], losses["control"])
        and result["paired"][1] < 0 and chosen["choices"] >= 100 and chosen["roi_interval"][0] > 0)
    return result, predictions, picks


def main():
    FOLDER.mkdir(exist_ok=True)
    prices, counts = archive_inputs()
    universe = list(universes(prices))
    excluded = set().union(*(set(quotes.match_key) for _, _, _, _, quotes, _ in universe))
    report = {}
    with threadpool_limits(limits=1):
        for stat, period, _, history, _, _ in universe:
            group = f"{stat}_{period}"
            result, forecast_rows, picks = challenge(wide(counts, period), history, excluded)
            report[group] = result
            print(group, result["fixtures"], result["candidate"]["choices"], result["screen_passed"], flush=True)
            for name, rows in (("predictions", forecast_rows), *picks.items()):
                rows.to_parquet(FOLDER / f"{group}_{name}.parquet", index=False)
    (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
