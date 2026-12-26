import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { expect, it, vi } from 'vitest';
import { ScrollToTop } from '../components/ScrollToTop';

function Buttons() {
  const navigate = useNavigate();
  return (
    <>
      <button onClick={() => { void navigate('/lag/b'); }}>annat lag</button>
      <button onClick={() => { void navigate('/lag/b?limit=50'); }}>filter</button>
      <button onClick={() => { void navigate('/statistik?visa=kort', { replace: true }); }}>flik</button>
      <button onClick={() => { void navigate('/statistik?visa=tur'); }}>länk till flik</button>
      <button onClick={() => { void navigate(-1); }}>bakåt</button>
    </>
  );
}

it('starts a new page at the top and leaves filters, tabs and the back button alone', () => {
  const scrolled = vi.fn();
  vi.stubGlobal('scrollTo', scrolled);
  render(<MemoryRouter initialEntries={['/lag/a']}><ScrollToTop /><Buttons /></MemoryRouter>);
  expect(scrolled).not.toHaveBeenCalled();
  const calls = (name: string) => {
    const before = scrolled.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name }));
    return scrolled.mock.calls.length - before;
  };
  expect(calls('annat lag')).toBe(1);
  expect(calls('filter')).toBe(0);
  expect(calls('flik')).toBe(1);
  expect(calls('länk till flik')).toBe(1);
  expect(calls('flik')).toBe(0);
  expect(calls('bakåt')).toBe(0);
});
