import type { HabitSide } from '../../components/habits/HabitTable';
import type { MarketOffer } from '../../domain/types';

/** Home teams shoot more. Share of the league mean per team, all seven leagues. */
const VENUE = { home: 1.115, away: 0.885 };

/** Shots the team is expected to take: the forecast of 218, then today's model, otherwise its own habit against the opponent's. */
export function shotForecast(offers: MarketOffer[], sides: HabitSide[], tone: 'home' | 'away'): number | null {
  const priced = offers.find((offer) => offer.statKey === 'totalShots' && offer.scope === tone && offer.period === 'ALL' && offer.valueModel === 'count' && (offer.average?.expected || offer.expected));
  const expected = priced?.average?.expected || priced?.expected;
  if (expected) return expected;
  const own = sides.find((side) => side.tone === tone)?.habits.traits.shots;
  const other = sides.find((side) => side.tone !== tone)?.habits.traits.shotsAgainst;
  return own && other ? own.expected * (other.expected / other.leagueAverage) * VENUE[tone] : null;
}
