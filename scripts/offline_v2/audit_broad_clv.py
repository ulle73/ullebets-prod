"""Cross-check blind picks and price joins independently in DuckDB."""

from pathlib import Path
import sys

import duckdb
from clv_broad import inputs, clean, KEY


def audit(folder):
    quotes = clean(inputs()[0])
    conn = duckdb.connect()
    conn.register("quotes", quotes)
    for name in ("prices", "v6"):
        conn.read_parquet(str(folder / f"{name}-panel.parquet")).create_view("panel")
        conn.read_parquet(str(folder / f"{name}-picks.parquet")).create_view("picks")
        join = " and ".join(f"q.{k}=p.{k}" for k in KEY)
        # Compare every row, including missing later prices, with an independent ordered lookup.
        bad = conn.sql(f"""
            with resolved as (
              select p.mid,p.offer,p.side,p.price,p.clv,p.kind,p.time_end,p.ready,p.start,
                     q.price as last_price,q.official as flag,q.time as last_time
              from panel p left join quotes q
                on {join} and q.time > p.ready and q.time < p.start
              qualify row_number() over(partition by p.mid,p.offer,p.side
                                          order by q.official desc,q.time desc)=1
            )
            select count(*) from resolved where
               (clv is null) != (last_time is null) or
               (last_time is not null and (time_end != last_time
               or abs(clv-100*(price/last_price-1))>1e-8
               or (kind='official') != flag))
        """).fetchall()[0][0]
        cross = conn.sql("""
           select count(*) from (select mid from panel group by mid having count(distinct stage)>1)
        """).fetchall()[0][0]
        volume = conn.sql("""
           select count(*) from (select rule,mid from picks group by all
           having count(*) != 2 or count(distinct offer) != 2)
        """).fetchall()[0][0]
        late = conn.sql("""
           select count(*) from panel where ready<time or ready>start-3600
           or (clv is not null and (time_end<=ready or time_end>=start))
        """).fetchall()[0][0]
        print(name, "join, cross-stage, volume, timing errors", bad, cross, volume, late)
        if bad or cross or volume or late:
            raise ValueError("Reconciliation failed")
        print(
            conn.sql("""
           select stage,count(distinct mid),count(distinct mid) filter(where clv is not null),
             count(clv),count(*) filter(where kind='official'),median(minutes) filter(where kind='last')
           from panel group by stage order by stage
        """).fetchall()
        )
        conn.execute("drop view panel")
        conn.execute("drop view picks")
    conn.close()


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
