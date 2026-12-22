"""117. First full-time quote in the joint 36–84h observation window."""
from ullebets_v2.ev_model.price_coherence import balanced

LOW = 36 * 3600
HIGH = 84 * 3600


def earlier_quotes(db):
    """Use raw eligible instants before taking first per scope. Do not mix corner sides."""
    return db.sql("""
        with simultaneous as (
            select * from receipts
            where valid and period='ALL' and snapshot_type='forward'
              and start-observed >= $1 and start-observed < $2
            qualify count(*) over(partition by match_key,event_id,stat_key,scope,line_value,observed)
                    = case when stat_key='cornerKicks' then 2 else 1 end
        ), openings as (
            select * from simultaneous
            qualify observed=min(observed) over(partition by match_key,event_id,stat_key,scope)
        ), closes as (
            select * from receipts where valid and period='ALL' and snapshot_type='closing'
            qualify row_number() over(partition by match_key,event_id,stat_key,scope,direction,line_value
                                      order by abs(start-observed-600),observed)=1
        )
        select f.match_key,f.event_id,f.home,f.away,f.start,f.stat_key,f.period,f.scope,f.direction,
               f.line_value,f.observed,f.odds,c.observed as closing_time,c.odds as closing_odds
        from openings f left join closes c
        using(match_key,event_id,stat_key,period,scope,direction,line_value)
        order by f.start,f.match_key,f.stat_key,f.scope,f.direction,f.line_value
    """, params=[LOW, HIGH]).df()


def first_anchors(quotes):
    if not (quotes.observed <= quotes.created).all():
        raise ValueError("Invalid decision time")
    valid = (quotes.start - quotes.observed < HIGH) & (quotes.start - quotes.created >= LOW)
    eligible = quotes[valid]
    first = eligible.groupby(["match_key", "stat", "scope"])["observed"].transform("min")
    return balanced(eligible[eligible.observed == first]).reset_index(drop=True)
