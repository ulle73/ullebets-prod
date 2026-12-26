import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { mayReload } from '../data/new-version';
import { PageGuard } from './PageGuard';

function Broken(): never {
  throw new Error('fel');
}

afterEach(() => vi.restoreAllMocks());

describe('a fault in one page', () => {
  it('shows a message there and is gone on the next page', () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const view = render(<><nav>Meny</nav><PageGuard page="/a"><Broken /></PageGuard></>);
    expect(screen.getByRole('alert')).toHaveTextContent('Sidan kunde inte visas');
    expect(screen.getByText('Meny')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ladda om' })).toBeInTheDocument();
    view.rerender(<><nav>Meny</nav><PageGuard page="/b"><p>Hel sida</p></PageGuard></>);
    expect(screen.getByText('Hel sida')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });
});

describe('a new version', () => {
  it('reloads once, not again and again', () => {
    const saved = new Map<string, string>();
    const store = { getItem: (key: string) => saved.get(key) ?? null, setItem: (key: string, value: string) => void saved.set(key, value) };
    expect(mayReload(store, 1_000_000)).toBe(true);
    expect(mayReload(store, 1_030_000)).toBe(false);
    expect(mayReload(store, 1_070_000)).toBe(true);
    expect(mayReload({ getItem: () => { throw new Error('stängt'); }, setItem: () => undefined }, 1)).toBe(false);
  });
});
