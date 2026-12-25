import * as Dialog from '@radix-ui/react-dialog';
import { Menu, X } from 'lucide-react';
import { lazy, Suspense, useState, type PropsWithChildren } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { localDateKey, useDashboard } from '../data/queries';
import { MatchRail } from './MatchRail';
import { TopNav } from './TopNav';

const MobileMatchDrawer = lazy(() => import('./MobileMatchDrawer').then((module) => ({ default: module.MobileMatchDrawer })));

export function AppShell({ children }: PropsWithChildren) {
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const [mobileMatchesOpen, setMobileMatchesOpen] = useState(false);
  const focusMode = location.pathname.startsWith('/matcher/');
  // Bets, the schedule and the model are not tied to a day, so the match list is hidden there.
  const showRail = !focusMode && !['/spel', '/matcher', '/modell'].some((path) => location.pathname.startsWith(path));
  const requestedDate = searchParams.get('date') || undefined;
  const dashboard = useDashboard(requestedDate, showRail);
  const matches = dashboard.data?.matches ?? [];
  const selectedDate = dashboard.data?.selectedDate ?? requestedDate ?? localDateKey();

  const changeDate = (date: string) => {
    const next = new URLSearchParams(searchParams);
    if (date) next.set('date', date);
    else next.delete('date');
    setSearchParams(next, { replace: false });
  };

  const rail = (
    <MatchRail
      matches={matches}
      selectedDate={selectedDate}
      onDateChange={changeDate}
      loading={dashboard.isLoading}
      failed={dashboard.isError}
    />
  );

  return (
    <>
      <a className="skip-link" href="#main-content">Hoppa till huvudinnehåll</a>
      <div className={`app-shell${focusMode ? ' app-shell--focus' : showRail ? '' : ' app-shell--wide'}`}>
        {showRail && <aside className="desktop-rail">{rail}</aside>}
        <section className="workspace-shell">
          {focusMode ? null : (
            <header className="workspace-header">
              <div className="brand-row">
                <Link className="brand" to="/spel" aria-label="Ullebets, till spelen"><span className="brand__mark">U</span><span>ULLEBETS</span></Link>
                <span className="preview-badge">Live</span>
              </div>
              <TopNav />
              {showRail && <div className="workspace-header__actions">
                <div className="mobile-menu">
                  <Dialog.Root open={mobileMatchesOpen} onOpenChange={setMobileMatchesOpen}>
                    <Dialog.Trigger asChild><button type="button" className="icon-button" aria-label="Öppna matcher"><Menu size={20} aria-hidden="true" /></button></Dialog.Trigger>
                    <Dialog.Portal>
                      <Dialog.Overlay className="drawer-overlay" />
                      <Dialog.Content className="drawer-content" aria-describedby={undefined}>
                        <Dialog.Title className="sr-only">Dagens matcher</Dialog.Title>
                        <Dialog.Close asChild><button type="button" className="drawer-close" aria-label="Stäng matcher"><X size={20} aria-hidden="true" /></button></Dialog.Close>
                        <Suspense fallback={<span role="status">Laddar matcherlista</span>}>
                          <MobileMatchDrawer>
                            {rail}
                          </MobileMatchDrawer>
                        </Suspense>
                      </Dialog.Content>
                    </Dialog.Portal>
                  </Dialog.Root>
                </div>
              </div>}
            </header>
          )}
          <main className="workspace" id="main-content" tabIndex={-1}>{children}</main>
        </section>
      </div>
    </>
  );
}
