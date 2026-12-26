import { useLayoutEffect, useRef } from 'react';
import { NavigationType, useLocation, useNavigationType } from 'react-router-dom';

/** A new page starts at its top. Back and forward keep their place, and so do filters that only change the address. */
export function ScrollToTop() {
  const { pathname, search } = useLocation();
  const how = useNavigationType();
  const view = new URLSearchParams(search).get('visa');
  const last = useRef(pathname);
  useLayoutEffect(() => {
    const moved = last.current !== pathname;
    last.current = pathname;
    // A link to another tab of the same page is a push, the tabs themselves replace the address.
    if (how !== NavigationType.Pop && (moved || how === NavigationType.Push)) window.scrollTo(0, 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- how alone changes with every filter
  }, [pathname, view]);
  return null;
}
