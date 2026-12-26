import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { EntityLink } from '../components/EntityLink';
import { MatchLine } from '../components/MatchLine';
import { PageHeader } from '../components/PageHeader';
import { Choice } from '../components/Choice';
import { Skeleton } from '../components/Skeleton';
import { StandingsTable } from '../components/StandingsTable';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { useLeague } from '../data/queries';
import { dayName, groupBy } from '../domain/count-bets';
import type { MatchSummary } from '../domain/types';
import { TEAM_PROFILE_PERIODS, TEAM_PROFILE_STATS } from '../domain/team-stats';

function pct(value:number,average:number|null){if(average===null||average===0)return '—';const diff=((value-average)/average)*100;return `${diff>0?'+':''}${diff.toLocaleString('sv-SE',{minimumFractionDigits:1,maximumFractionDigits:1})} %`;}

const COUNTRIES:Record<string,string>={Australia:'Australien',Brazil:'Brasilien',England:'England',France:'Frankrike',Germany:'Tyskland',Italy:'Italien',Netherlands:'Nederländerna',Spain:'Spanien'};

export function LeaguePage(){
 const{leagueId}=useParams();const query=useLeague(leagueId);const[context,setContext]=useState('home');const[orientation,setOrientation]=useState('for');const[period,setPeriod]=useState('ALL');const[stat,setStat]=useState('');const[choice,setChoice]=useState<boolean|null>(null);const[now]=useState(()=>Date.now());
 if(query.isLoading)return <Skeleton title="Hämtar liga"/>;
 if(query.isError||!query.data)return <StateNotice state="failed" title="Ligan kunde inte hämtas" detail="Ligan finns inte eller datakällan kunde inte nås."/>;
 const{league,teams,matches,table}=query.data;const statRows=query.data.statRows??[];const available=new Set(statRows.map((row)=>row.statKey));const stats=TEAM_PROFILE_STATS.filter((row)=>available.has(row.statKey));const selectedStat=stat||(available.has('totalShots')?'totalShots':stats[0]?.statKey)||'';const teamByKey=new Map(teams.map((team)=>[team.teamKey,team]));
 const ranking=statRows.filter((row)=>row.context===context&&row.orientation===orientation&&row.period===period&&row.statKey===selectedStat).sort((a,b)=>b.value-a.value);
 // The answer is newest first; upcoming matches read better with the nearest first.
 const finished=(match:MatchSummary)=>match.state==='finished'||now-Date.parse(match.startTime!)>3*3_600_000;
 // Between seasons there is nothing ahead, so start with the played ones.
 const played=choice??!matches.some((match)=>match.startTime&&!finished(match));
 const chosen=matches.filter((match)=>match.startTime&&finished(match)===played);const shown=(played?chosen:[...chosen].reverse()).slice(0,30);
 return <div className="page-stack">
  <PageHeader eyebrow={COUNTRIES[league.country??'']??league.country??'Liga'} title={league.leagueName??'Okänd liga'} subtitle={`${teams.length} lag`}/>
  {table&&<section className="product-section"><div className="section-heading"><h2>Tabell</h2></div><StandingsTable table={table} teams={teams}/></section>}
  <section className="product-section"><div className="section-heading"><h2>Statistik per match</h2></div>
   <div className="bet-filters"><select className="bet-select" aria-label="Statistik" value={selectedStat} onChange={(e)=>setStat(e.target.value)}>{stats.map((row)=><option value={row.statKey} key={row.statKey}>{row.label}</option>)}</select><Choice label="Hemma eller borta" value={context} onChange={setContext} options={[['home','Hemma'],['away','Borta']]}/><Choice label="Egna eller motståndarnas" value={orientation} onChange={setOrientation} options={[['for','Egna'],['against','Motståndarnas']]}/><Choice label="Period" value={period} onChange={setPeriod} options={TEAM_PROFILE_PERIODS.map((row)=>[row.period,row.label])}/></div>
   {ranking.length===0?<StateNotice state="empty" title="Ingen ranking i kombinationen" detail="Välj något annat."/>:<div className="stats-table" role="table"><div className="stats-row stats-row--head" role="row"><span>Lag</span><span>Värde</span><span>Plats</span><span>Mot ligan</span></div>{ranking.map((row,index)=>{const rankedTeam=teamByKey.get(row.teamKey);return <div className="stats-row" role="row" key={`${row.teamKey}:${row.context}:${row.orientation}:${row.statKey}:${row.period}`}><strong className="stats-row__team"><TeamCrest name={row.teamName} imageUrl={rankedTeam?.teamImageUrl} teamId={rankedTeam?.teamId} teamKey={row.teamKey} size="xs"/><EntityLink kind="team" id={row.teamKey}>{row.teamName}</EntityLink></strong><span>{row.value.toLocaleString('sv-SE',{minimumFractionDigits:1,maximumFractionDigits:1})}</span><span>{index+1}</span><span>{pct(row.value,row.leagueAverage)}</span></div>;})}</div>}
  </section>
  {!table&&<section className="product-section"><div className="section-heading"><h2>Lag</h2></div>{teams.length===0?<StateNotice state="empty" title="Inga lag hittades" detail="Lagdata saknas för ligan."/>:<div className="entity-grid">{teams.map((team)=><EntityLink kind="team" id={team.teamKey} className="entity-card entity-card--team" key={team.teamKey}><TeamCrest name={team.teamName} imageUrl={team.teamImageUrl} teamId={team.teamId} teamKey={team.teamKey} size="md"/><span className="entity-card__copy"><strong>{team.teamName??team.teamKey}</strong><small>{team.optaRank?`Opta #${team.optaRank}`:'Lagprofil'}</small></span></EntityLink>)}</div>}</section>}
  <section className="product-section"><div className="section-heading"><h2>Matcher</h2><Choice label="Kommande eller spelade" value={played?'ja':''} onChange={(value)=>setChoice(value==='ja')} options={[['','Kommande'],['ja','Spelade']]}/></div>{shown.length===0?<StateNotice state="empty" title="Inga matcher hittades" detail="Nya matcher dyker upp när de är hämtade."/>:groupBy(shown,(match)=>dayName(match.startTime!)).map(([day,rows])=><section className="match-league" key={day}><h3>{day}</h3><ul>{rows.map((match)=><MatchLine match={match} key={match.matchKey}/>)}</ul></section>)}</section>
 </div>;
}
