import { PageTitle } from '../components/PageTitle';
import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { Choice } from '../components/Choice';
import { EntityLink } from '../components/EntityLink';
import { FormTable } from '../components/habits/FormTable';
import { HabitTable, type HabitSide } from '../components/habits/HabitTable';
import { BookedNote, BookedTable } from '../components/habits/BookedTable';
import { SetTakers } from '../components/habits/SetTakers';
import { PlayerCountChoice, PlayerCountNote, PlayerCountTable, usePlayerCountChoice } from '../components/habits/PlayerCountTable';
import { MissingShots, ShooterChoice, ShooterNote, ShooterTable, useShooterChoice } from '../components/habits/ShooterTable';
import { TeamKeys } from '../components/habits/TeamKeys';
import { FollowTeam } from '../components/FollowTeam';
import { GoalShares } from '../components/GoalShares';
import { PastGames } from '../components/PastGames';
import { TeamShotMap } from '../components/TeamShotMap';
import { TeamMatches } from '../components/TeamMatches';
import { Skeleton } from '../components/Skeleton';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { TeamLeagueComparisonChart } from '../components/TeamLeagueComparisonChart';
import { useTeam } from '../data/queries';
import { findings, groupsIn, type TraitGroup } from '../domain/habits';
import { ordinal } from '../domain/recent';
import { SectionNav, type Section } from './match-detail/SectionNav';
import { allMatchesContext, buildTeamStatChartRows, pastGames, TEAM_PROFILE_PERIODS, type ProfileContextKey, type StatPeriod } from '../domain/team-stats';

const VENUES:Record<ProfileContextKey,{name:string;text:string;games:string}>={all:{name:'Alla',text:'alla matcher',games:'Alla matcher'},home:{name:'Hemma',text:'hemma',games:'Hemmamatcher'},away:{name:'Borta',text:'borta',games:'Bortamatcher'}};

export function TeamPage(){
 const{teamId}=useParams();const query=useTeam(teamId);const[contextKey,setContextKey]=useState<ProfileContextKey>('all');const choice=useShooterChoice();const counted=usePlayerCountChoice();const[period,setPeriod]=useState<StatPeriod>('ALL');const[group,setGroup]=useState<TraitGroup>('shots');
 if(query.isLoading)return <Skeleton title="Hämtar lagprofil"/>;
 if(query.isError||!query.data)return <StateNotice state="empty" title="Lagprofil saknas" detail="Ingen lagprofil kunde hittas."/>;
 const data=query.data;const{team,league}=data;const contexts={...data.contexts,all:allMatchesContext(data.contexts)};const activeKey:ProfileContextKey=contexts[contextKey]?contextKey:contexts.home?'home':'away';const availableContext=contexts[activeKey];
 const forRows=buildTeamStatChartRows(availableContext,activeKey,'for');const againstRows=buildTeamStatChartRows(availableContext,activeKey,'against');const games=pastGames(data.contexts,activeKey);
 const habits=(contexts.home??contexts.away)?.specials?.habits;const teamName=team.teamName??team.teamKey;const sides:HabitSide[]=habits&&Object.keys(habits.traits).length?[{tone:'home',name:teamName,habits}]:[];const keys=findings(teamName,habits);const groups=groupsIn(sides.map((side)=>side.habits));
 const venues:ProfileContextKey[]=contexts.all?['all','home','away']:['home','away'];
 const hasHabits=Boolean(habits&&sides.length);
 const parts:Section[]=[...(data.context?.goals?.team?[['mal','Mål']] satisfies Section[]:[]),...(hasHabits?[['sticker-ut','Sticker ut'],['skyttar','Skyttar']] satisfies Section[]:[]),...(hasHabits&&data.context?.shots?[['skottplatser','Skottplatser']] satisfies Section[]:[]),...(hasHabits&&habits?.booked?.length?[['kort','Kort']] satisfies Section[]:[]),...(hasHabits&&habits?.players?.length?[['fouls','Fouls']] satisfies Section[]:[]),...(hasHabits?[['vanor','Vanor'],['form','Form']] satisfies Section[]:[]),...(availableContext?[['nyckeltal','Nyckeltal']] satisfies Section[]:[])];
 return <div className="page-stack team-profile-page">
  <header className="team-profile-header">
   <div className="team-profile-header__identity">
    <TeamCrest name={team.teamName} imageUrl={team.teamImageUrl} teamId={team.teamId} teamKey={team.teamKey} size="lg" />
    <div className="team-profile-header__copy">
     {league?<EntityLink kind="league" id={league.leagueKey} className="team-profile-header__league">{league.leagueName??'Liga'}</EntityLink>:<span className="team-profile-header__league">Lagprofil</span>}
     <PageTitle name={team.teamName??team.teamKey} /><h1>{team.teamName??team.teamKey}</h1>
     <div className="team-profile-header__meta">
      {data.context?.place?<span><strong>{ordinal(data.context.place.position)}</strong> av {data.context.place.teams}, {data.context.place.points} poäng</span>:null}
      {team.optaRank!==null?<span>Opta-rank <strong>#{team.optaRank}</strong></span>:null}
      {team.optaRating!==null?<span>Rating <strong>{team.optaRating.toLocaleString('sv-SE')}</strong></span>:null}
     </div>
    </div>
   </div>
   <div className="team-profile-header__controls">
    <div className="team-profile-header__filter">
     <span>Spelplats</span>
     <div className="segmented">{venues.map((key)=><button type="button" key={key} disabled={!contexts[key]} className={activeKey===key?'is-active':''} onClick={()=>setContextKey(key)} aria-pressed={activeKey===key}>{VENUES[key].name}</button>)}</div>
    </div>
    <FollowTeam teamKey={team.teamKey}/>
    {league?<EntityLink kind="league" id={league.leagueKey} className="team-profile-header__league-link">Öppna ligan</EntityLink>:null}
   </div>
  </header>
  <TeamMatches teamKey={team.teamKey} matches={data.matches} recent={data.context?.recent??[]}/>
  {parts.length>2&&<SectionNav sections={parts}/>}
  {data.context?.goals?.team&&<section id="mal" className="team-section"><h2>Mål i matcherna</h2><GoalShares teams={[{name:teamName,tone:'home',goals:data.context.goals.team}]} league={data.context.goals.league}/></section>}
  {habits&&sides.length?<>
   <section id="sticker-ut" className="team-section"><h2>Det här sticker ut</h2>{keys.length?<TeamKeys findings={keys}/>:<p className="habit-note">Laget skiljer sig inte tydligt från ligan i det vi mäter.</p>}</section>
   <section id="skyttar" className="team-section"><header><h2>Skyttar</h2>{habits.shooters.length>0&&<ShooterChoice {...choice}/>}</header><MissingShots shooters teams={[{name:teamName,habits}]}/>{habits.shooters.length>0&&<><ShooterTable view={choice.view} line={choice.line} rows={habits.shooters.map((shooter)=>({shooter}))}/><ShooterNote line={choice.line} view={choice.view} shooters={habits.shooters}/><SetTakers sides={[{name:teamName,tone:'home',habits}]}/></>}</section>
   {data.context?.shots&&<TeamShotMap data={data.context.shots} league={league?.leagueKey} name={teamName}/>}
   {habits.booked?.length?<section id="kort" className="team-section"><h2>Får kort oftare än andra</h2><BookedTable rows={habits.booked.map((player)=>({player}))}/><BookedNote/></section>:null}
   {habits.players?.length?<section id="fouls" className="team-section"><header><h2>Fouls, tacklingar och passningar</h2><PlayerCountChoice {...counted} players={habits.players}/></header><PlayerCountTable stat={counted.stat} line={counted.line} rows={habits.players.map((player)=>({player}))}/><PlayerCountNote stat={counted.stat}/></section>:null}
   <section id="vanor" className="team-section"><header><h2>Vanor mot ligan</h2>{groups.length>1&&<Choice label="Vilka vanor" value={group} onChange={setGroup} options={groups}/>}</header>{group==='style'&&<MissingShots teams={sides}/>}<HabitTable sides={sides} group={group}/><p className="habit-note">Fylld prick och fet siffra: tydligt annorlunda än ligan. Annars kan det vara slump.</p></section>
   <section id="form" className="team-section"><h2>Form mot motståndet, senaste 5</h2><FormTable sides={sides}/><p className="habit-note">”Normalt mot dem” är vad ett genomsnittligt lag får mot samma fem motståndare.</p></section>
  </>:null}
  {!availableContext?<StateNotice state="empty" title="Statistik saknas" detail="Ingen aktuell hemma- eller bortaprofil finns."/>:<>
   <div id="nyckeltal" className="team-section">
   <div className="period-choice"><Choice label="Del av matchen" value={period} onChange={setPeriod} options={TEAM_PROFILE_PERIODS.map(({period:key,label})=>[key,key==='ALL'?'Hela matchen':label])}/></div>
   <TeamLeagueComparisonChart period={period} title={`${team.teamName}, egna`} subtitle={`Lagets egna nyckeltal · ${VENUES[activeKey].text}`} accessibleName="Lagets statistik jämfört med ligan" rows={forRows}/>
   <TeamLeagueComparisonChart period={period} title={`${team.teamName}, motståndarna`} subtitle={`Motståndarnas nyckeltal mot laget · ${VENUES[activeKey].text}`} accessibleName="Motståndarnas statistik mot laget jämfört med ligan" rows={againstRows}/>
   </div>
   {games.length?<PastGames key={activeKey} title={VENUES[activeKey].games} games={games}/>:null}
  </>}
 </div>;
}
