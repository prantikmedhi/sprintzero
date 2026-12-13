import Link from 'next/link';
import { Wordmark } from './Logo';
import { NAV, GITHUB } from '@/lib/nav';

export function Footer() {
  return (
    <footer className="ft">
      <div className="wrap">
        <div className="ft-top">
          <div>
            <Wordmark size={28} />
            <p className="body-s" style={{ marginTop: 16, maxWidth: '34ch' }}>
              The open-source LLM router. Each request goes to the cheapest model that can answer it.
            </p>
          </div>
          <div>
            <h4>Product</h4>
            <ul>{NAV.slice(0, 3).map((n) => <li key={n.href}><Link href={n.href}>{n.label}</Link></li>)}</ul>
          </div>
          <div>
            <h4>Project</h4>
            <ul>{NAV.slice(3).map((n) => <li key={n.href}><Link href={n.href}>{n.label}</Link></li>)}<li><a href={GITHUB}>GitHub</a></li></ul>
          </div>
          <div>
            <h4>License</h4>
            <ul><li><a href={`${GITHUB}/blob/main/LICENSE`}>MIT</a></li><li><a href="https://pypi.org/project/sprintzero/">PyPI</a></li></ul>
          </div>
        </div>
        <div className="ft-big" aria-hidden>sprint<span className="z">zero</span></div>
        <div className="ft-bot">
          <span>Read it, fork it, run it in production.</span>
          <span className="mono">base_url = "http://localhost:8080/v1"</span>
        </div>
      </div>
    </footer>
  );
}
