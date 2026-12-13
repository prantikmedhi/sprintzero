import Link from 'next/link';
import { Mark } from '@/components/Logo';
import { Arrow } from '@/components/Icons';

export default function NotFound() {
  return (
    <section className="nf">
      <div style={{ display: 'grid', justifyItems: 'center' }}>
        <Mark size={120} />
        <h1 className="h-xl">No route here.</h1>
        <p className="lede" style={{ marginBottom: 32 }}>This request didn’t match a page. Let’s send it somewhere that can answer.</p>
        <Link className="btn btn-ink" href="/">Back to the start <Arrow /></Link>
      </div>
    </section>
  );
}
