import { PageTitle } from '../components/PageTitle';
import { ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <section className="not-found-page">
      <PageTitle name="Sidan saknas" /><p className="eyebrow">404</p>
      <h1>Sidan kunde inte hittas</h1>
      <p>Adressen pekar inte på en giltig Ullebets-sida.</p>
      <Link className="primary-button" to="/matcher"><ArrowLeft size={15} aria-hidden="true" />Till matcherna</Link>
    </section>
  );
}
