import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { betViews, searchFor, viewOf } from '../components/bet-views';
import { modelNames } from '../components/model-names';
import { openFilters, pickView, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const views = betViews.flatMap(([, group]) => group);
const view = (key: string) => views.find((row) => row.key === key)!;

describe('the row above the bets', () => {
  it('has every model that Topplistan links to, each at an address of its own', () => {
    // 218 at bet365 is Modell 218 with bet365 chosen in the filter, and the four tests of the copy share a page.
    const shared = (key: string) => (key === 'bet365' ? 'average_218' : key.replace(/^tipster[A-D]$/, 'tipster'));
    expect(Object.keys(modelNames).filter((key) => !views.some((row) => row.key === key))).toEqual(['bet365', 'tipsterA', 'tipsterB', 'tipsterC', 'tipsterD']);
    for (const row of views) expect(viewOf(new URLSearchParams(row.search)).key).toBe(row.key);
    for (const [key, [, , search]] of Object.entries(modelNames)) expect(viewOf(new URLSearchParams(search)).key).toBe(shared(key));
  });

  it('keeps graded bets and the filters when the model changes', () => {
    const from = (search: string, key: string) => searchFor(view(key), new URLSearchParams(search)).toString();
    expect(from('visa=rattade&typ=shotsOnGoal', 'bestPrice')).toBe('typ=shotsOnGoal&visa=pris&klart=ja');
    expect(from('visa=pris&klart=ja', 'average_218')).toBe('visa=rattade');
    expect(from('visa=oense&domare=pinnacle', 'disagreement')).toBe('visa=oense');
    expect(from('visa=rattade&bolag=bet365', 'count_model_v1')).toBe('modell=dagens&visa=rattade');
    expect(from('visa=rattade', 'board')).toBe('visa=topplista');
    expect(from('visa=tipsterkopian&prov=A&klart=ja', 'standing')).toBe('visa=still&klart=ja');
  });

  it('shows one model at a time and says what each of them does', async () => {
    renderApp('/spel');
    fireEvent.click(await screen.findByRole('button', { name: 'Byt modell. Nu visas Modell 218' }));
    const panel = within(screen.getByRole('dialog', { name: 'Välj modell' }));
    expect(panel.getByRole('button', { name: 'Modell 218' })).toHaveAttribute('aria-pressed', 'true');
    expect(panel.getByRole('button', { name: 'Bästa pris' })).toHaveAccessibleDescription('218 hos det bolag som betalar mest');
    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    await pickView('Pinnacle som domare');
    expect(shownView()).toBe('Pinnacle som domare');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('says which filters are on, and takes them off one by one or all at once', async () => {
    renderApp('/spel?styrka=sakrare&typ=shotsOnGoal&tid=last');
    const chips = () => screen.queryAllByRole('button', { name: /^Ta bort filtret/ }).map((chip) => chip.textContent);
    await screen.findByRole('button', { name: 'Filter' });
    expect(chips()).toEqual(['Skott på mål', 'Bara säkrare', 'Sista oddset']);
    fireEvent.click(screen.getByRole('button', { name: 'Ta bort filtret Skott på mål' }));
    expect(chips()).toEqual(['Bara säkrare', 'Sista oddset']);
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Rensa' }));
    expect(chips()).toEqual([]);
  });
});
