import type { Metadata } from 'next';
import { SplitHeading } from '@/components/SplitHeading';
import { Mark } from '@/components/Logo';
import { Swatches } from '@/components/Swatches';

export const metadata: Metadata = {
  title: 'Brand',
  description: 'The SprintZero mark, palette, sizes, clear space and usage rules.',
  alternates: { canonical: '/brand/' },
  openGraph: { title: 'Brand · SprintZero', description: 'The SprintZero mark, palette, sizes, clear space and usage rules.', url: '/brand/' },
};

function Word({ size, ring, route }: { size: number; ring: string; route: string }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: size * 0.3, fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: size, letterSpacing: '-0.055em', color: ring, lineHeight: 1 }}>
      <Mark size={size * 1.25} ring={ring} route={route} />
      <span>sprint<span style={{ color: route }}>zero</span></span>
    </span>
  );
}

export default function Brand() {
  return (
    <>
      <section className="ph">
        <div className="wrap ph-grid">
          <div>
            <p className="kicker">Brand · primary mark</p>
            <SplitHeading as="h1" className="h-l" immediate>The zero opens where the route passes through it.</SplitHeading>
          </div>
          <p className="lede" data-reveal>Every request enters low and leaves on the track that can answer it. The mark is that sentence: a ring with two gaps, and one route.</p>
        </div>
      </section>

      <section className="band band-paper">
        <div className="wrap" style={{ display: 'grid', gap: 20 }}>
          <div className="brand-hero" data-reveal="stagger">
            <div className="tile" style={{ minHeight: 460, background: '#fff' }}>
              <Mark size={280} ring="#07080B" route="#1766C4" />
              <span className="cap">primary · on light</span>
            </div>
            <div className="tile tile-dark" style={{ minHeight: 460 }}>
              <Mark size={280} ring="#F1F4F7" route="#6FB5FC" />
              <span className="cap">primary · on dark</span>
            </div>
          </div>
          <div className="brand-hero" data-reveal="stagger">
            <div className="tile" style={{ background: '#fff' }}><Word size={46} ring="#07080B" route="#1766C4" /><span className="cap">horizontal</span></div>
            <div className="tile" style={{ background: '#fff' }}>
              <div style={{ display: 'grid', justifyItems: 'center', gap: 18 }}>
                <Mark size={96} ring="#07080B" route="#1766C4" />
                <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 40, letterSpacing: '-0.055em' }}>sprint<span style={{ color: '#1766C4' }}>zero</span></span>
              </div>
              <span className="cap">stacked</span>
            </div>
          </div>
          <div className="brand-hero" data-reveal="stagger">
            <div className="tile" style={{ background: '#fff' }}>
              <span style={{ width: 168, height: 168, borderRadius: 40, background: '#07080B', display: 'grid', placeItems: 'center', boxShadow: '0 30px 60px -30px rgba(7,8,11,.5)' }}>
                <Mark size={116} ring="#F1F4F7" route="#6FB5FC" />
              </span>
              <span className="cap">app icon</span>
            </div>
            <div className="tile" style={{ background: '#fff' }}>
              <Mark size={180} ring="#07080B" route="#07080B" />
              <span className="cap">one colour</span>
            </div>
          </div>
        </div>
      </section>

      <section className="band">
        <div className="wrap">
          <div className="sh">
            <div><p className="kicker">Palette</p><SplitHeading className="h-l">Four colours. Two blues.</SplitHeading></div>
            <p className="lede" data-reveal>The light-ground route is a darker blue; #6FB5FC does not hold contrast on white. Click a swatch to copy it.</p>
          </div>
          <div data-reveal><Swatches /></div>
        </div>
      </section>

      <section className="band band-paper">
        <div className="wrap split" style={{ alignItems: 'start' }}>
          <div data-reveal>
            <p className="kicker">Sizes</p>
            <h2 className="h-m" style={{ marginBottom: 36 }}>Holds its shape down to 16 px.</h2>
            <div className="sizes">
              {[64, 32, 24, 16].map((s) => (
                <figure key={s}><Mark size={s} /><figcaption>{s} px</figcaption></figure>
              ))}
            </div>
          </div>
          <div data-reveal>
            <p className="kicker">Clear space</p>
            <div className="clear">
              <div className="clear-box"><Mark size={160} /></div>
            </div>
            <p className="body-s" style={{ marginTop: 14 }}>Keep one third of the mark’s height clear on every side.</p>
          </div>
        </div>
      </section>

      <section className="band">
        <div className="wrap">
          <div className="sh"><div><p className="kicker">Never</p><SplitHeading className="h-l">Three ways to break it.</SplitHeading></div></div>
          <div className="never" data-reveal="stagger">
            <div className="panel">
              <svg viewBox="0 0 120 120" width="64" height="64" aria-hidden><g fill="none" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round"><circle cx="60" cy="60" r="33" stroke="#07080B" /><path d="M10 80 H36 L62 42 H110" stroke="#1766C4" /></g></svg>
              <b>Close the gaps in the ring</b>
            </div>
            <div className="panel">
              <svg viewBox="0 0 120 120" width="64" height="64" aria-hidden><g fill="none" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"><path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke="#07080B" /><path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke="#07080B" /><path d="M10 80 H36 L62 42 H110" stroke="#1766C4" /></g></svg>
              <b>Thin the strokes</b>
            </div>
            <div className="panel">
              <svg viewBox="0 0 120 120" width="64" height="64" aria-hidden><g fill="none" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round"><path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke="#07080B" /><path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke="#07080B" /><path d="M10 60 H110" stroke="#1766C4" /></g></svg>
              <b>Flatten the route</b>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
