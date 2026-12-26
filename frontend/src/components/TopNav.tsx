import { NavLink, useLocation } from 'react-router-dom';
import { sharedDateSearch } from '../domain/navigation';

interface Route { to: string; label: string; end?: boolean }
const primaryRoutes: Route[] = [
  { to: '/', label: 'Start', end: true },
  { to: '/spel', label: 'Spel' },
  { to: '/matcher', label: 'Matcher' },
  { to: '/statistik', label: 'Statistik' },
  { to: '/modell', label: 'Modell', end: true },
];
const olderRoutes: Route[] = [
  { to: '/oversikt', label: 'Översikt' },
  { to: '/auto', label: 'Spel & resultat' },
  { to: '/watchlist', label: 'Watchlist' },
  { to: '/historik', label: 'Historik' },
  { to: '/modell/gamla', label: 'Modell & proof' },
  { to: '/systemstatus', label: 'Systemstatus' },
];

export function TopNav() {
  const location = useLocation();
  const sharedSearch = sharedDateSearch(location.search);
  const link = (route: Route) => (
    <NavLink key={route.to} end={route.end ?? false} to={`${route.to}${sharedSearch}`} className={({ isActive }) => `top-nav__link${isActive ? ' is-active' : ''}`}>
      {route.label}
    </NavLink>
  );
  return (
    <nav className="top-nav" aria-label="Huvudnavigation">
      {primaryRoutes.map(link)}
      <span className="top-nav__older">{olderRoutes.map(link)}</span>
    </nav>
  );
}
