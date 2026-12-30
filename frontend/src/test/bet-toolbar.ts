import { fireEvent, screen, within } from '@testing-library/react';

/** What a person does to see another model: opens the list and picks a name. */
export async function pickView(name: string) {
  fireEvent.click(await screen.findByRole('button', { name: /^Byt modell/ }));
  fireEvent.click(within(screen.getByRole('dialog', { name: 'Välj modell' })).getByRole('button', { name }));
}

/** Opens the filters, unless they are open already, and gives back the panel. */
export async function openFilters() {
  const open = screen.queryByRole('dialog', { name: 'Filter' });
  if (!open) fireEvent.click(await screen.findByRole('button', { name: 'Filter' }));
  return within(screen.getByRole('dialog', { name: 'Filter' }));
}

/** The model the page says it is about. */
export const shownView = () => screen.getByRole('button', { name: /^Byt modell/ }).textContent;
