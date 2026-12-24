"""099. Offline-only recovery from V1 snapshot receipts, independent of price outcomes."""

# Use a dedicated connection. Naive source times are UTC, never host-local.
def load_receipts(db):
    db.execute("SET TimeZone='UTC'")
    db.execute("""
        create temp view identity_map as
        with ids as (
            select distinct match_id,event_id from lines
            union select distinct match_id,event_id from snapshots
        ), unique_pairs as (
            select * from ids
            qualify count(*) over(partition by match_id)=1 and count(*) over(partition by event_id)=1
        )
        select distinct match_id,event_id,league_name,home_team_name,away_team_name,
               a.match_key,a.start,a.home,a.away
        from lines join unique_pairs using(match_id,event_id)
        join (select distinct match_key,start,home,away from archive) a
          on a.match_key='sofascore:'||match_id and kickoff_ts=a.start
          and home_team_id=a.home and away_team_id=a.away
        where match_mapping_method='exact_match_id'
          and league_name in ('Premier League','Bundesliga','Serie A','A-League','A-League Men',
                              'LaLiga','La Liga','Ligue 1')
        qualify count(distinct (league_name,home_team_name,away_team_name))
                over(partition by match_id)=1
    """)
    db.execute("""
        create temp table receipts as
        with data as (
            select match_key,match_id,event_id,start,home,away,stat_key,period,scope,direction,
                   line_value,snapshot_type,epoch(try_cast(snapshot_fetched_at as timestamptz)) as observed,
                   odds_decimal
            from snapshots join identity_map using(match_id,event_id,league_name,home_team_name,away_team_name)
            where scope in ('home','away','total') and line_value>0 and line_value%1=.5
              and ((stat_key='cornerKicks' and period in ('ALL','1ST','2ND') and direction in ('over','under'))
                   or (stat_key in ('totalShots','shotsOnGoal') and period='ALL' and direction='over'))
        )
        select match_key,match_id,event_id,start,home,away,stat_key,period,scope,direction,
               line_value,snapshot_type,observed,min(odds_decimal) as odds,count(*) as copies,
               count(distinct odds_decimal) = 1 and count(odds_decimal)=count(*)
                 and isfinite(min(odds_decimal)) and min(odds_decimal)>1 as valid
        from data
        where (snapshot_type='forward' and start-observed>900)
           or (snapshot_type='closing' and start-observed between 300 and 900)
        group by all
    """)


def recover(db):
    load_receipts(db)
    audit = db.sql("""
        select count(*) as instants, sum(copies-1) as repeats,
               count(*) filter(where valid is not true) as rejected
        from receipts
    """).fetchall()[0]
    pairs = db.sql("""
        with first_price as (
            select * from receipts where valid and snapshot_type='forward'
            qualify row_number() over(partition by match_id,event_id,stat_key,period,scope,direction,line_value
                                      order by observed)=1
        ), last_price as (
            select * from receipts where valid and snapshot_type='closing'
            qualify row_number() over(partition by match_id,event_id,stat_key,period,scope,direction,line_value
                                      order by abs(start-observed-600),observed)=1
        ), known as (
            select distinct match_id,event_id,stat_key,period,true as present
            from lines where is_primary_target and has_latest_prematch_snapshot
              and has_authoritative_teamstats_outcome and match_mapping_method='exact_match_id'
        )
        select f.match_key,f.event_id,f.home,f.away,f.start,f.stat_key,f.period,f.scope,f.direction,
               f.line_value,f.observed,f.odds,c.observed as closing_time,c.odds as closing_odds,
               known.present is null as missing_block
        from first_price f left join last_price c
            using(match_id,event_id,stat_key,period,scope,direction,line_value)
        left join known using(match_id,event_id,stat_key,period)
        order by f.start,f.match_key,f.stat_key,f.period,f.scope,f.direction,f.line_value
    """).df()
    return pairs, dict(instants=audit[0], repeats=audit[1], rejected=audit[2])
