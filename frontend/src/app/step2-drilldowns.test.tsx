import { fireEvent, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { renderApp } from '../test/render-app';

const profileStats=['shotsOnGoal','totalShots','cornerKicks','yellowCards','freeKicks','fouls','totalTackle','offsides','goalKicks','throwIns'];
function statSide(multiplier:number){return Object.fromEntries(profileStats.map((statKey,index)=>[statKey,{ALL:{value:(index+1)*multiplier,rank:index+1,history:[]},'1ST':{value:(index+1)*multiplier/2,rank:index+1,history:[]},'2ND':{value:(index+1)*multiplier/2,rank:index+1,history:[]}}]));}

const emptyDashboard={selectedDate:'2026-08-13',timezone:'Europe/Stockholm',generatedAt:'2026-08-12T20:00:00Z',matchupSource:'missing',matches:[],matchups:[]};
const match={matchKey:'m1',sourceMatchId:1,sourceDate:'2026-08-13',startTime:'2026-08-13T18:00:00Z',leagueKey:'league-a',leagueName:'League A',homeTeamKey:'home',awayTeamKey:'away',homeTeamName:'Home FC',awayTeamName:'Away FC',statusType:'finished',state:'finished',homeScore:1,awayScore:2,resultFetchedAt:'2026-08-13T21:00:00Z'};

function main(){return within(screen.getByRole('main'));}

describe('step 2 drilldown pages',()=>{
 it('team page compares all playable stats for and against without positive bars below zero',async()=>{
  renderApp('/lag/home',{'/api/v1/dashboard':emptyDashboard,'/api/v1/teams/home':{
   team:{teamKey:'home',leagueKey:'league-a',teamId:1,teamName:'Home FC',teamImageUrl:null,optaId:null,optaRank:22,optaRating:81.2,capturedAt:null},
   league:{leagueKey:'league-a',leagueName:'League A',leagueId:1,country:'SE',seasonId:2026,categoryId:null,groupId:null,capturedAt:null},
   contexts:{home:{profileKey:'p',profileDate:'current',generatedAt:'2026-08-12T20:00:00Z',matchType:'home',leagueTeamCount:18,savedAt:null,games:[{matchId:77,matchKey:'past-77',date:'2026-08-10',timestamp:null,opponentName:'Opponent FC',opponentTeamKey:'opp',homeScore:2,awayScore:1}],statistics:{for:statSide(1.3),against:statSide(.8),leagueAverage:{for:statSide(1),against:statSide(1)}},specials:{firstGoal:{scoreFirstPercentage:0.6}},behaviour:null},away:null},matches:[]
  }});
  expect(await main().findByRole('heading',{name:'Home FC'})).toBeInTheDocument();
  expect(main().getByRole('button',{name:/^hemma$/i})).toBeInTheDocument();
  const forChart=main().getByRole('region',{name:'Lagets statistik jämfört med ligan'});
  const againstChart=main().getByRole('region',{name:'Motståndarnas statistik mot laget jämfört med ligan'});
  expect(within(forChart).getAllByText('Insparkar')).toHaveLength(3);
  expect(within(forChart).getAllByText('Inkast')).toHaveLength(3);
  expect(within(againstChart).getAllByText('Insparkar')).toHaveLength(3);
  expect(within(againstChart).getAllByText('Inkast')).toHaveLength(3);
  expect(forChart.querySelectorAll('[data-stat-bar]')).toHaveLength(30);
  expect(againstChart.querySelectorAll('[data-stat-bar]')).toHaveLength(30);
  expect(forChart.querySelectorAll('.team-bars__column')).toHaveLength(30);
  expect(againstChart.querySelectorAll('.team-bars__column')).toHaveLength(30);
  expect(forChart.querySelectorAll('.team-comparison-chart__axis-label')).toHaveLength(30);
  expect(againstChart.querySelectorAll('.team-comparison-chart__axis-label')).toHaveLength(30);
  expect(forChart.querySelector('[data-stat-bar="shotsOnGoal:ALL"]')).toHaveAttribute('data-bar-origin','zero');
  expect(main().queryByRole('button',{name:'Första halvlek'})).not.toBeInTheDocument();
  expect(main().getByRole('link',{name:/Opponent FC/})).toHaveAttribute('href','/lag/opp');
  expect(main().getByRole('link',{name:/2–1/})).toHaveAttribute('href','/matcher/past-77');
 });

 it('league page provides stat explorer rankings backed by teamprofile rows',async()=>{
  renderApp('/liga/league-a',{'/api/v1/dashboard':emptyDashboard,'/api/v1/leagues/league-a':{
   league:{leagueKey:'league-a',leagueName:'League A',leagueId:1,country:'SE',seasonId:2026,categoryId:null,groupId:null,capturedAt:null},
   teams:[{teamKey:'home',leagueKey:'league-a',teamId:1,teamName:'Home FC',teamImageUrl:null,optaId:null,optaRank:22,optaRating:81.2,capturedAt:null}],matches:[match],
   statRows:[{teamKey:'home',teamName:'Home FC',context:'home',orientation:'for',statKey:'fouls',period:'ALL',value:13,rank:2,leagueAverage:10}]
  }});
  expect(await main().findByRole('heading',{name:'League A'})).toBeInTheDocument();
  expect(main().getByRole('heading',{name:'Statistik per match'})).toBeInTheDocument();
  expect(main().getByText('13,0')).toBeInTheDocument();
  expect(main().getByText('+30,0 %')).toBeInTheDocument();
 });

 it('league page shows the table with what the chances were worth, and a deduction',async()=>{
  const row={played:10,won:0,drawn:0,lost:0,scored:20,conceded:10,points:0,expectedScored:12,expectedConceded:11,zone:null};
  renderApp('/liga/league-a',{'/api/v1/dashboard':emptyDashboard,'/api/v1/leagues/league-a':{
   league:{leagueKey:'league-a',leagueName:'League A',leagueId:1,country:'SE',seasonId:2026,categoryId:null,groupId:null,capturedAt:null},
   teams:[{teamKey:'home',leagueKey:'league-a',teamId:1,teamName:'Home FC',teamImageUrl:null,optaId:null,optaRank:22,optaRating:81.2,capturedAt:null}],matches:[match],statRows:[],
   table:{fetchedAt:'2026-12-26T05:00:00Z',rows:[
    {...row,position:1,teamKey:'home',teamName:'Home',won:8,lost:2,points:20,zone:'Champions League'},
    {...row,position:2,teamKey:'other',teamName:'Other FC',won:2,lost:8,points:6,scored:10,conceded:20,expectedScored:11,expectedConceded:12,zone:'Relegation'}]}
  }});
  const line=(await main().findByRole('rowheader',{name:/Home FC/})).closest('tr')!;
  expect(line).toHaveTextContent('+10');expect(line).toHaveTextContent('+1');
  expect(main().getByText(/Home FC ligger 9 mål över sina chanser\./)).toHaveTextContent('Other FC ligger 9 mål under. En stor del av sådant brukar vara tur som inte håller i sig. Home FC har 4 poängs avdrag.');
  expect(main().getByRole('list',{name:'Vad placeringarna ger'})).toHaveTextContent('1Champions League2Nedflyttning');
  expect(main().queryByRole('heading',{name:'Lag'})).not.toBeInTheDocument();
 });

 it('team page shows the next matches in order, the last results and the place in the table',async()=>{
  const coming=(matchKey:string,startTime:string,rival:string)=>({...match,matchKey,startTime,state:'upcoming',homeTeamKey:'x',homeTeamName:rival,awayTeamKey:'t1',awayTeamName:'Home FC'});
  renderApp('/lag/t1',{'/api/v1/dashboard':emptyDashboard,'/api/v1/teams/t1':{
   team:{teamKey:'t1',leagueKey:'league-a',teamId:1,teamName:'Home FC',teamImageUrl:null,optaId:null,optaRank:null,optaRating:null,capturedAt:null},league:null,contexts:{home:null,away:null},
   matches:[coming('n2','2099-01-10T15:00:00Z','Later FC'),coming('n1','2099-01-03T15:00:00Z','Sooner FC'),coming('n0','2025-11-08T15:00:00Z','Lost result FC')],
   context:{recent:[{matchKey:'g1',startTime:'2026-12-20T15:00:00Z',atHome:true,opponentKey:'y',opponentName:'Rival FC',scored:2,conceded:0,expectedScored:.8,expectedConceded:1.7}],place:{position:3,points:30,teams:20}}
  }});
  const games=within(await main().findByRole('region',{name:'Matcher'}));
  expect(games.getAllByRole('listitem').map((item)=>item.textContent)).toEqual([expect.stringMatching(/Sooner FC.*16:00, borta$/),expect.stringMatching(/Later FC.*16:00, borta$/)]);
  expect(games.getByText('3 poäng på 1 match. Mål 2–0, chanser 0,8–1,7.')).toBeInTheDocument();
  expect(main().getByText(/av 20, 30 poäng/)).toHaveTextContent('3:e av 20, 30 poäng');
 });

 it('every button in the team page menu leads to a part that is on the page',async()=>{
  const habits={version:'habits_v1',matches:15,traits:{shots:{value:17,leagueAverage:13,expected:16,matches:15,clear:true,rank:1,teams:20}},form:{},shooters:[],shotMaps:{have:10,of:10},booked:[]};
  const side={profileKey:'p',profileDate:'current',generatedAt:'2026-08-12T20:00:00Z',matchType:'home',leagueTeamCount:18,savedAt:null,games:[],statistics:{for:statSide(1.3),against:statSide(.8),leagueAverage:{for:statSide(1),against:statSide(1)}},specials:{habits},behaviour:null};
  renderApp('/lag/t1',{'/api/v1/dashboard':emptyDashboard,'/api/v1/teams/t1':{
   team:{teamKey:'t1',leagueKey:'league-a',teamId:1,teamName:'Home FC',teamImageUrl:null,optaId:null,optaRank:null,optaRating:null,capturedAt:null},league:null,contexts:{home:side,away:null},matches:[],context:{recent:[],place:null,goals:{team:{all:{matches:18,over15:14,over25:11,over35:5,both:12,clean:4,blank:3},home:{matches:9,over15:8,over25:6,over35:3,both:7,clean:2,blank:1},away:{matches:9,over15:6,over25:5,over35:2,both:5,clean:2,blank:2}},league:{matches:360,over15:270,over25:198,over35:108,both:200,clean:100,blank:100}}}
  }});
  const menu=within(await main().findByRole('navigation',{name:'Hoppa på sidan'})).getAllByRole('button');
  expect(menu.map((button)=>button.textContent)).toEqual(['Mål','Sticker ut','Skyttar','Vanor','Form','Nyckeltal']);
  expect(main().getByRole('row',{name:/Över 2,5 mål/})).toHaveTextContent('Över 2,5 mål61 %11 av 1867 %6 av 956 %5 av 955 %');
  for(const id of ['sticker-ut','skyttar','vanor','form','nyckeltal'])expect(document.getElementById(id)).toBeInTheDocument();
 });

 it('match page shows the last results with their chances, the meetings and the places',async()=>{
  const game={matchKey:'g1',startTime:'2026-12-20T15:00:00Z',atHome:true,opponentKey:'x',opponentName:'Rival FC',scored:2,conceded:0,expectedScored:.8,expectedConceded:1.7};
  renderApp('/matcher/m1',{'/api/v1/dashboard':emptyDashboard,'/api/v1/matches/m1':{
   match,matchups:[],matchupSource:'missing',leagueAverageMatchups:[],checkpoints:[],teamStats:[],result:null,actualStats:[],marketOffers:[],forwardSelections:[],forwardResults:[],
   context:{home:[game,{...game,matchKey:'g2',atHome:false,scored:1,conceded:1}],away:[{...game,matchKey:'g3',scored:0,conceded:3,expectedScored:null,expectedConceded:null}],meetings:[],places:{home:{position:3,points:30},away:{position:12,points:14}}}
  }});
  const form=within(await main().findByRole('region',{name:'Senaste matcherna'}));
  expect(form.getByText('4 poäng på 2 matcher. Mål 3–1, chanser 1,6–3,4.')).toBeInTheDocument();
  expect(form.getByText('0 poäng på 1 match. Mål 0–3.')).toBeInTheDocument();
  expect(form.queryByRole('heading',{name:'Inbördes möten'})).not.toBeInTheDocument();
  expect(main().getByText('3:e, 30 poäng')).toBeInTheDocument();expect(main().getByText('12:e, 14 poäng')).toBeInTheDocument();
 });

 it('match page shows result, market odds, actuals and registered forward evidence',async()=>{
  renderApp('/matcher/m1',{'/api/v1/dashboard':emptyDashboard,'/api/v1/prices/m1':{matchKey:'m1',eventUrl:null,earlier:{home:[],away:[]},lines:{},goalBets:{home:'Home FC',away:'Away FC',fetchedAt:null,three:[2,3.4,3.6],both:null,double:null,totals:[[2.5,1.9,1.9]],homeGoals:[],awayGoals:[],handicap:[],scores:[[1,0,7]],scorers:[['A Striker',2.5]]},cornerBets:{home:'Home FC',away:'Away FC',fetchedAt:null,handicap:[],whole:{most:null,totals:[[9.5,1.9,1.8]],home:[[5.5,1.9,1.8]],away:[[4.5,1.9,1.8]]},first:{most:null,totals:[],home:[],away:[]},second:{most:null,totals:[],home:[],away:[]}}},'/api/v1/matches/m1':{
   match,matchups:[],matchupSource:'missing',leagueAverageMatchups:[],checkpoints:[],teamStats:[],result:{homeScore:1,awayScore:2,fetchedAt:null,mappingConfidence:'exact',hasMatchDetails:true,hasIncidents:true,hasShotmap:true},
   actualStats:[{statKey:'fouls',period:'ALL',scope:'away',actualValue:14,mappingConfidence:'exact'}],marketOffers:[{offerKey:'o1',eventId:'e1',statKey:'fouls',scope:'away',period:'ALL',line:12.5,overOdds:1.9,underOdds:1.8,sourceProvider:'kambi',payloadKind:'kambi',updatedAt:'2026-08-13T15:00:00Z',modelSupport:'model_missing',modelSupportReason:'stat_key_not_trained',supportedDirections:[]}],
   forwardSelections:[{selectionKey:'s1',predictionKey:'p1',matchKey:'m1',leagueKey:'league-a',leagueName:'League A',homeTeamKey:'home',awayTeamKey:'away',homeTeamName:'Home FC',awayTeamName:'Away FC',statKey:'fouls',period:'ALL',scope:'away',direction:'over',lineValue:12.5,selectedOdds:1.9,predictedWinProbability:0.61,expectedRoiUnits:0.159,modelId:'v6',modelStatus:'forward_test_only',policyId:'p',policyStatus:null,snapshotKey:null,offerKey:null,oddsSnapshotTime:null,predictionCreatedAt:null,matchStartTime:null,validForForwardEvaluation:true,invalidForModel:false}],
   forwardResults:[{resultLoopKey:'r1',predictionKey:'p1',selectionKey:'s1',trackingKey:null,matchKey:'m1',leagueKey:'league-a',leagueName:'League A',homeTeamKey:'home',awayTeamKey:'away',homeTeamName:'Home FC',awayTeamName:'Away FC',statKey:'fouls',period:'ALL',scope:'away',direction:'over',lineValue:12.5,savedOdds:1.9,savedAt:null,oddsSnapshotTime:null,predictionCreatedAt:null,matchStartTime:null,settlementStatus:'settled',settlementResult:'win',actualValue:14,homeValue:null,awayValue:null,win:true,roiUnits:.9,pnlUnits:.9,stakeUnits:1,actualSource:null,actualSourceStatus:null,settledAt:null,validForPerformance:true,invalidForModel:false,resultLoopStatus:'settled',statusReason:null,openingOdds:null,latestObservedOdds:null,closingOdds:1.8,closingQuality:'t10',closingSnapshotLabel:'T-10',closingSnapshotTime:null,officialClv:true,clvBasis:null,clvStatus:'available',clvPct:5.5,beatClosingLine:true,prematchObservationCount:3,refreshedAt:null}]
  }});
  expect(await main().findByText('1–2')).toBeInTheDocument();
  fireEvent.click(main().getByRole('tab',{name:'Odds'}));
  expect(main().getByRole('region',{name:'Frisparkar'})).toBeInTheDocument();
  expect(main().getByText('1,90')).toBeInTheDocument();
  expect(main().getByRole('heading',{name:'Äldre modellers spel'})).toBeInTheDocument();
  expect(await main().findByRole('button',{name:'Målskytt'})).toBeInTheDocument();
  expect(within(main().getByRole('navigation',{name:'Hoppa på sidan'})).getAllByRole('button').map((button)=>button.textContent)).toEqual(['Unibet','Målspel','Målskytt','Hörnspel']);
  fireEvent.click(within(main().getByLabelText('Matchperiod')).getByRole('button',{name:'Första halvlek'}));
  expect(main().queryByRole('navigation',{name:'Hoppa på sidan'})).not.toBeInTheDocument();
  expect(main().getByText('CLV +5,5 %')).toBeInTheDocument();
 });
});
