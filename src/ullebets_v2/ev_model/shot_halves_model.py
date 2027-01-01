"""Shots and shots on target in each half, from a number for the whole match. Standard library only.

Research test 412, 1 January 2027: a team's shots in the match times the part it usually has in that half. The parts and the spread come from 2,786 matches before July 2026.
On 1,392 matches after that the level was 0.6 to 2.1 percent low, the chances were right (slope .97 to 1.01) and the guesses were better than the league's average by 8 to 11 errors.
It has never been compared with a bookmaker's odds on halves, since nobody has such old odds. So it says what to expect, and its value is not proven. No paper bets are placed on it.
"""
from __future__ import annotations

VERSION = "shot_halves_v1"
# stat -> half -> the home team's part, the away team's part, the spread of the match and of one team
PARTS = {
    "totalShots": {"1ST": (.4547195343018357, .4514440660865178, 1.0954779990198482, 1.3339316203923393), "2ND": (.5452804656981642, .5485559339134821, 1.1903461071018495, 1.6491515934745038)},
    "shotsOnGoal": {"1ST": (.4507285564067898, .4518000184145106, .9749028553764206, 1.038608117206714), "2ND": (.5492714435932101, .5481999815854893, 1.0025770693298806, 1.1386792925667706)},
}


def split(stat: str, whole: dict[str, float]) -> dict[tuple[str, str], tuple[float, float]]:
    """(half, scope) -> the mean there and its spread. whole: scope -> the mean in the match. The match is shared as its teams are when both are known."""
    out = {}
    for half, (home, away, match_spread, team_spread) in PARTS[stat].items():
        for scope, share in (("home", home), ("away", away)):
            if scope in whole:
                out[half, scope] = whole[scope] * share, team_spread
        if "all" in whole:
            h, a = whole.get("home", 1.), whole.get("away", 1.)
            out[half, "all"] = whole["all"] * (h * home + a * away) / (h + a), match_spread
    return out
