"""128. Check simultaneous corners without reading grades into the optimization."""
import gzip
from hashlib import sha256
import json

import pandas as pd

from run_ordinal import FOLDER, RAW_HASH, SOURCE, digest, inputs, link
from ullebets_v2.ev_model.corner_bounds import TOLERANCE, bound
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

LADDERS = "426fd085a7c69e5118169e5a99e9e6d350a2fec30f3f6f42a55a775bf9477bf5"
OUT = FOLDER.parent / "research_128"


def main():
    content = gzip.decompress((FOLDER / "ladders.json.gz").read_bytes())
    if sha256(content).hexdigest() != LADDERS or digest() != RAW_HASH:
        raise ValueError("Unexpected source")
    data = json.loads(content)
    if data["source"] != SOURCE:
        raise ValueError("Wrong universe")
    source, _ = inputs(SOURCE)
    # 083 verifies membership across the original universe. Remove
    # excluded anchors and their prices before forming any price set.
    prices = link(source["prices"], data["rows"])
    valid = prices[(prices.stat == "cornerKicks") & ~prices.snapshot_key.isin(excluded_snapshot_keys())]
    identity = ["match_key", "event_id", "start", "observed", "raw_payload_hash"]
    cases = []
    skipped = 0
    for key, frame in valid.groupby(identity):
        supported = frame[frame.v6.notna()]
        if set(supported.scope) != {"home", "away", "all"}:
            skipped += 1
            continue
        decision = supported.created.max()
        if not key[3] <= decision < key[2]:
            raise ValueError("Invalid decision timestamp")
        offers = frame[["scope", "line", "odds", "under"]].itertuples(index=False, name=None)
        result = bound(list(offers))
        cases.append(dict(zip(identity, key), decision=decision, lines=len(frame), **result))
    rows = pd.DataFrame(cases)
    if rows.empty or rows.duplicated(["match_key", "observed"]).any():
        raise ValueError("Empty or conflicting receipts")
    delta = rows.floor - rows.single
    report = dict(matches=rows.match_key.nunique(), receipts=len(rows), lines=int(rows.lines.sum()),
                  skipped=skipped, max_gap=float((rows.ceiling - rows.floor).abs().max()),
                  consistent=int((rows.ceiling <= 1 + TOLERANCE).sum()),
                  conflicts=int((rows.floor > 1 + TOLERANCE).sum()),
                  improvement=int((delta > TOLERANCE).sum()), largest_change=float(delta.max()),
                  best=float(rows.floor.max()), median=float(rows.floor.median()))
    OUT.mkdir(exist_ok=True)
    rows.to_parquet(OUT / "bounds.parquet", index=False)
    text = json.dumps(report, indent=2, allow_nan=False)
    (OUT / "report.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
