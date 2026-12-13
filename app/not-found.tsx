import type { Metadata } from 'next';
import Link from 'next/link';
import { Mark } from '@/components/Logo';
import { Arrow } from '@/components/Icons';
import { PAGES } from '@/lib/site';

export const metadata: Metadata = { title: 'Page not found', robots: { index: false } };

export default function NotFound() {
  return (
    <section className="nf">
      <div className="nf-in">
        <div className="nf-code" aria-hidden>
          4<Mark size={150} />4
        </div>
        <h1 className="h-l">No route matched this request.</h1>
        <p className="lede">The page you asked for doesn’t exist, or it moved. Here are the tracks that can answer it.</p>
        <div className="nf-links">
          {PAGES.map((p) => (
            <Link key={p.path} href={p.path} className="nf-link">
              <span>{p.title}</span>
              <span className="mono muted">{p.path}</span>
              <Arrow />
            </Link>
          ))}
        </div>
        <Link className="btn btn-ink" href="/">Back to the start <Arrow /></Link>
      </div>
    </section>
  );
}
