import type { Metadata } from 'next';
import Link from 'next/link';
import { SplitHeading } from '@/components/SplitHeading';
import { Scorer } from '@/components/Scorer';
import { Modes } from '@/components/Modes';
import { CodeTabs } from '@/components/CodeTabs';
import { Arrow } from '@/components/Icons';

export const metadata: Metadata = {
  title: 'How it works',
  description: 'How SprintZero scores each request in under 50 ms, routes it directly or through a cascade, and logs what every call cost.',
  alternates: { canonical: '/how-it-works/' },
  openGraph: { title: 'How it works · SprintZero', description: 'How SprintZero scores each request in under 50 ms, routes it directly or through a cascade, and logs what every call cost.', url: '/how-it-works/' },
};

const TRACE = [
  { t: '14:02:11.204', req: 'Summarise this ticket', s: 0.04, m: 'small', tok: '412', cost: '$0.0001', would: '$0.0024', lat: '38 ms' },
  { t: '14:02:11.389', req: 'Classify sentiment', s: 0.02, m: 'small', tok: '96', cost: '$0.0000', would: '$0.0006', lat: '41 ms' },
  { t: '14:02:12.017', req: 'Refactor auth middleware', s: 0.94, m: 'frontier', tok: '6,880', cost: '$0.0412', would: '$0.0412', lat: '44 ms' },
  { t: '14:02:12.550', req: 'Explain this 300-line diff', s: 0.49, m: 'mid', tok: '1,204', cost: '$0.0021', would: '$0.0072', lat: '36 ms' },
  { t: '14:02:13.101', req: 'Answer from the FAQ', s: 0.12, m: 'esc', tok: '233 + 640', cost: '$0.0040', would: '$0.0052', lat: '47 ms' },
  { t: '14:02:13.672', req: 'Extract the invoice date', s: 0.06, m: 'small', tok: '233', cost: '$0.0001', would: '$0.0014', lat: '35 ms' },
];

const HATCH = [
  {
    id: 'force',
    label: 'force_model',
    file: 'per request',
    code: `resp = client.chat.completions.create(
    model="auto",
    messages=messages,
    extra_body={"force_model": "frontier"},  # bypass routing for this call«hl»
)`,
  },
  {
    id: 'named',
    label: 'Named model',
    file: 'per request',
    code: `# Name a model instead of "auto" and the router steps aside.
resp = client.chat.completions.create(
    model="your-frontier-model",«hl»
    messages=messages,
)`,
  },
];

export default function HowItWorks() {
  return (
    <>
      <section className="ph">
        <div className="hero-glow" style={{ right: '-30vmax', top: '-30vmax' }} />
        <div className="wrap ph-grid">
          <div>
            <p className="kicker">How it works</p>
            <SplitHeading as="h1" className="h-xl" immediate>A decision in under 50 ms.</SplitHeading>
          </div>
          <p className="lede" data-reveal>SprintZero never asks a model which model to use. It reads the request you already sent, scores it, and picks a track — then writes down what that cost so the savings are a number you can check.</p>
        </div>
      </section>

      <section className="band band-paper">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">1 · Score</p>
              <SplitHeading className="h-l">Cheap signals, read before the call.</SplitHeading>
            </div>
            <p className="lede" data-reveal>Length, tool use, code and customer tier are all in the request already. Weighted together they give a difficulty score. Pick a request, then move the threshold.</p>
          </div>
          <div data-reveal><Scorer /></div>
        </div>
      </section>

      <section className="band">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">2 · Route &amp; 3 · Check</p>
              <SplitHeading className="h-l">Two ways to route.</SplitHeading>
            </div>
            <p className="lede" data-reveal>Direct mode trusts the score. Cascade mode lets the small model try, then checks its answer against your bar before anything reaches the caller.</p>
          </div>
          <div data-reveal><Modes /></div>
        </div>
      </section>

      <section className="band band-paper">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">4 · Log</p>
              <SplitHeading className="h-l">Every call, priced twice.</SplitHeading>
            </div>
            <p className="lede" data-reveal>The trace table keeps what each request cost and what it would have cost on the frontier model. Savings are the difference, summed.</p>
          </div>
          <div className="tbl-wrap" data-reveal>
            <table>
              <thead>
                <tr><th>time</th><th>request</th><th className="num">score</th><th>answered by</th><th className="num">tokens</th><th className="num">cost</th><th className="num">all-frontier</th><th className="num">routing</th></tr>
              </thead>
              <tbody>
                {TRACE.map((r) => (
                  <tr key={r.t}>
                    <td className="mono muted" style={{ fontSize: 13 }}>{r.t}</td>
                    <td>{r.req}</td>
                    <td className="num">{r.s.toFixed(2)}</td>
                    <td>
                      {r.m === 'esc'
                        ? <span className="pill-s esc">small → frontier</span>
                        : <span className={`pill-s ${r.m === 'frontier' ? 'frontier' : 'small'}`}>{r.m}</span>}
                    </td>
                    <td className="num">{r.tok}</td>
                    <td className="num">{r.cost}</td>
                    <td className="num muted">{r.would}</td>
                    <td className="num">{r.lat}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">Sample rows to show the shape of the table — not benchmark results.</p>
        </div>
      </section>

      <section className="band">
        <div className="wrap split">
          <div data-reveal><CodeTabs tabs={HATCH} group="hatch" /></div>
          <div className="split-side" data-reveal="stagger">
            <div>
              <p className="kicker">Escape hatches</p>
              <h2 className="h-m" style={{ marginBottom: 16 }}>You can always turn it off.</h2>
              <p>Override one request with <code>force_model</code>, name a model to bypass the router, or flip the global kill switch to pin all traffic to the frontier model — no deploy needed.</p>
            </div>
            <div><Link className="btn btn-ink" href="/quickstart/">Set it up <Arrow /></Link></div>
          </div>
        </div>
      </section>
    </>
  );
}
