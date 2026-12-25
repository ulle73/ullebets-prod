import { NavLink, useLocation } from 'react-router-dom';
import { sharedDateSearch } from '../domain/navigation';

const primaryRoutes: { to: string; label: string; end?: boolean }[] = [
  { to: '/spel', label: 'Spel' },
  { to: '/matcher', label: 'Matcher' },
  { to: '/modell', label: 'Modell', end: true },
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
  return (
    <nav className="top-nav" aria-label="Huvudnavigation">
      {primaryRoutes.map((route) => (
        <NavLink key={route.to} end={route.end ?? false} to={`${route.to}${sharedSearch}`} className={({ isActive }) => `top-nav__link${isActive ? ' is-active' : ''}`}>
          {route.label}
        </NavLink>
      ))}
    </nav>
  );
}
