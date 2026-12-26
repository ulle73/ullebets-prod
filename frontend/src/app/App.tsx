import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes, useLocation, useParams } from 'react-router-dom';
import { AppShell } from '../components/AppShell';
import { PageGuard } from '../components/PageGuard';
import { ScrollToTop } from '../components/ScrollToTop';
import { Skeleton } from '../components/Skeleton';
import { matchDetailPath, publicMatchId } from '../domain/match-route';

const AutoPage = lazy(() => import('../pages/AutoPage').then((module) => ({ default: module.AutoPage })));
const BetsPage = lazy(() => import('../pages/BetsPage').then((module) => ({ default: module.BetsPage })));
const HistoryPage = lazy(() => import('../pages/HistoryPage').then((module) => ({ default: module.HistoryPage })));
const LeaguePage = lazy(() => import('../pages/LeaguePage').then((module) => ({ default: module.LeaguePage })));
const MatchDetailPage = lazy(() => import('../pages/MatchDetailPage').then((module) => ({ default: module.MatchDetailPage })));
const MatchesPage = lazy(() => import('../pages/MatchesPage').then((module) => ({ default: module.MatchesPage })));
const ModelOverviewPage = lazy(() => import('../pages/ModelOverviewPage').then((module) => ({ default: module.ModelOverviewPage })));
const ModelPage = lazy(() => import('../pages/ModelPage').then((module) => ({ default: module.ModelPage })));
const NotFoundPage = lazy(() => import('../pages/NotFoundPage').then((module) => ({ default: module.NotFoundPage })));
const StartPage = lazy(() => import('../pages/StartPage').then((module) => ({ default: module.StartPage })));
const StatisticsPage = lazy(() => import('../pages/StatisticsPage').then((module) => ({ default: module.StatisticsPage })));
const OverviewPage = lazy(() => import('../pages/OverviewPage').then((module) => ({ default: module.OverviewPage })));
const SystemStatusPage = lazy(() => import('../pages/SystemStatusPage').then((module) => ({ default: module.SystemStatusPage })));
const TeamPage = lazy(() => import('../pages/TeamPage').then((module) => ({ default: module.TeamPage })));
const WatchlistPage = lazy(() => import('../pages/WatchlistPage').then((module) => ({ default: module.WatchlistPage })));

function MatchRoute() {
  const { matchId } = useParams();
  if (!matchId) return <Navigate to="/matcher" replace />;
  const neutralMatchId = publicMatchId(matchId);
  if (neutralMatchId !== matchId) return <Navigate to={matchDetailPath(matchId)} replace />;
  return <MatchDetailPage />;
}

function LegacyResultsRedirect() {
  const location = useLocation();
  const search = new URLSearchParams(location.search);
  search.set('status', 'settled');
  return <Navigate to={`/auto?${search.toString()}`} replace />;
}

export function App() {
  const { pathname } = useLocation();
  return (
    <AppShell>
      <ScrollToTop />
      <PageGuard page={pathname}><Suspense fallback={<Skeleton title="Laddar vy" />}>
        <Routes>
          <Route path="/" element={<StartPage />} />
          <Route path="/spel" element={<BetsPage />} />
          <Route path="/oversikt" element={<OverviewPage />} />
          <Route path="/auto" element={<AutoPage />} />
          <Route path="/watchlist" element={<WatchlistPage />} />
          <Route path="/resultatloop" element={<LegacyResultsRedirect />} />
          <Route path="/historik" element={<HistoryPage />} />
          <Route path="/matcher" element={<MatchesPage />} />
          <Route path="/matcher/:matchId" element={<MatchRoute />} />
          <Route path="/statistik" element={<StatisticsPage />} />
          <Route path="/lag/:teamId" element={<TeamPage />} />
          <Route path="/liga/:leagueId" element={<LeaguePage />} />
          <Route path="/modell" element={<ModelOverviewPage />} />
          <Route path="/modell/gamla" element={<ModelPage />} />
          <Route path="/systemstatus" element={<SystemStatusPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense></PageGuard>
    </AppShell>
  );
}
