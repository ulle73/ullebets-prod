import type { CSSProperties } from 'react';
import type { StatPeriod, TeamStatChartRow } from '../domain/team-stats';

interface Props { /** The part of the match the list shows. The standing bars have room for all three. */ period:StatPeriod; title:string; subtitle:string; accessibleName:string; rows:TeamStatChartRow[]; }

function barColor(value:number|null){if(value===null)return 'transparent';if(value>=5)return 'var(--chart-positive)';if(value<=-5)return 'var(--chart-negative)';return 'var(--chart-neutral)';}
/** The end of the scale, the same upwards and downwards. */
function boundFor(rows:TeamStatChartRow[]):number{return Math.ceil(Math.max(20,...rows.map((row)=>Math.abs(row.deviationPct??0)))/20)*20;}
function barStyle(value:number,bound:number):CSSProperties{const width=Math.abs(value)/bound*50;return{left:`${value<0?50-width:50}%`,width:`${width}%`,background:barColor(value)};}

/** Bars from the league average, drawn with plain elements: a chart library was 300 kB for this one picture. */
function Bars({rows,bound}:{rows:TeamStatChartRow[];bound:number}){return <div className="team-bars">
 {[1,.5,0,-.5,-1].map((step)=><i key={step} className={step===0?'team-bars__line is-average':'team-bars__line'} style={{top:`${50-step*50}%`}}><span>{step>0?'+':step<0?'−':''}{Math.abs(step*bound)}%</span></i>)}
 {rows.map((row)=><div key={row.rowKey} className="team-bars__column" title={`${row.label}, ${row.periodLabel}: ${row.deviationLabel}`}>
  {row.deviationPct!==null&&<b className={row.deviationPct<0?'is-below':undefined} style={{height:`${Math.abs(row.deviationPct)/bound*50}%`,background:barColor(row.deviationPct)}}><span>{row.deviationLabel}</span></b>}
 </div>)}
</div>;}

export function TeamLeagueComparisonChart({period,title,subtitle,accessibleName,rows}:Props){const bound=boundFor(rows);const hasComparableData=rows.some((row)=>row.deviationPct!==null);return <section data-period={period} className="team-comparison-chart" role="region" aria-label={accessibleName}>
 <header className="team-comparison-chart__header">
  <div><h2>{title}</h2><p>{subtitle}<span> · totalt, 1:a och 2:a halvlek</span></p></div>
  <div className="team-comparison-chart__legend" aria-label="Förklaring"><span><i className="is-positive"/>Över ligasnitt</span><span><i className="is-neutral"/>Nära snitt</span><span><i className="is-negative"/>Under ligasnitt</span><span><i className="is-average"/>Ligasnitt</span></div>
 </header>
 <div className="team-comparison-chart__plot" aria-hidden="true">
  {hasComparableData?<Bars rows={rows} bound={bound}/>:<div className="team-comparison-chart__empty">Ligasnitt saknas för jämförelsen.</div>}
 </div>
 <div className="team-comparison-chart__values team-comparison-chart__values--all-periods" role="list" aria-label="Statvärden">{rows.map((row)=><div role="listitem" key={row.rowKey} data-stat-bar={row.rowKey} data-period={row.period} data-bar-origin="zero" className="team-comparison-chart__value"><strong>{row.valueLabel}</strong><span className="team-comparison-chart__axis-label"><span>{row.label}</span><small>{row.periodLabel}</small></span><span className="team-comparison-chart__bar" aria-hidden="true">{row.deviationPct===null?null:<i style={barStyle(row.deviationPct,bound)}/>}</span><span className="team-comparison-chart__deviation">{row.deviationLabel}</span></div>)}</div>
</section>;}
