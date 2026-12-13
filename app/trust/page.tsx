import type { Metadata } from 'next';
import Link from 'next/link';
import { SplitHeading } from '@/components/SplitHeading';
import { Arrow, Eye, Target, Receipt, Shuffle, Server, Scale, Tick, Github } from '@/components/Icons';
import { GITHUB } from '@/lib/nav';

export const metadata: Metadata = {
  title: 'Trust',
  description: 'Shadow mode, your own eval set, per-request cost, provider failover, self-hosting and an MIT licence.',
  alternates: { canonical: '/trust/' },
  openGraph: { title: 'Trust · SprintZero', description: 'Shadow mode, your own eval set, per-request cost, provider failover, self-hosting and an MIT licence.', url: '/trust/' },
};

const PARTS = [
  { icon: Eye, title: 'Shadow mode', body: 'Route for real while also calling the frontier model, and compare. Turn routing on only once the diff is boring.' },
  { icon: Target, title: 'Your own eval set', body: 'Point it at 100 labelled prompts from your domain. The router tunes against your bar, not a public benchmark.' },
  { icon: Receipt, title: 'Per-request cost', body: 'Every call carries what it cost and what it would have cost. The dashboard is arithmetic, not estimation.' },
  { icon: Shuffle, title: 'Provider failover', body: 'A rate-limited or down provider fails over automatically instead of surfacing as a 429 in your app.' },
  { icon: Server, title: 'Self-hostable', body: 'One container, your infrastructure, your keys. Nothing about your prompts has to leave your network.' },
  { icon: Scale, title: 'MIT licensed', body: 'Read it, fork it, run it in production. The hosted version is a convenience, never a lock-in.' },
];

export default function Trust() {
  return (
    <>
      <section className="ph">
        <div className="wrap ph-grid">
          <div>
            <p className="kicker">Trust</p>
            <SplitHeading as="h1" className="h-xl" immediate>Cheaper only counts if it’s still right.</SplitHeading>
          </div>
          <p className="lede" data-reveal>A router that saves money and quietly degrades answers is worse than no router. Everything here exists so you can see what it did, check it, and undo it.</p>
        </div>
      </section>

      <section className="band band-paper">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">Shadow mode</p>
              <SplitHeading className="h-l">Read the diff before you trust it.</SplitHeading>
            </div>
            <p className="lede" data-reveal>In shadow mode both models answer. Your users get the frontier answer; you get the comparison, request by request.</p>
          </div>
          <div className="diff" data-reveal>
            <div>
              <span className="who"><span>small model · routed</span><span>212 tok</span></span>
              <p>Your refund for order 4417 was issued on 9 December and should reach your card within 5–7 business days. You’ll get an email when it lands.</p>
            </div>
            <div>
              <span className="who"><span>frontier model · shadow</span><span>236 tok</span></span>
              <p>Good news — the refund for order 4417 went out on 9 December. Card refunds usually take 5–7 business days to appear, and we’ll email you once it does.</p>
            </div>
            <div className="diff-foot">
              <span className="pill-s small"><Tick size={14} /> passes your bar</span>
              <span className="mono body-s">same facts · same action · tone differs</span>
            </div>
          </div>
          <p className="note">Sample answers to show the comparison view.</p>
        </div>
      </section>

      <section className="band">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">What keeps it honest</p>
              <SplitHeading className="h-l">Six parts, no black box.</SplitHeading>
            </div>
          </div>
          <div className="trust" data-reveal="stagger">
            {PARTS.map(({ icon: Icon, title, body }) => (
              <div className="trust-item" key={title}>
                <span className="ic"><Icon /></span>
                <div><h3 className="h-s">{title}</h3><p>{body}</p></div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="band band-paper">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">Where it runs</p>
              <SplitHeading className="h-l">Your network, or ours. Same code.</SplitHeading>
            </div>
          </div>
          <div className="compare" data-reveal="stagger">
            <div className="panel">
              <h3 className="h-m">Self-hosted</h3>
              <ul>
                {['One container on your infrastructure', 'Your provider keys never leave it', 'Prompts stay inside your network', 'MIT licence — fork it, run it, change it'].map((t) => <li key={t}><Tick />{t}</li>)}
              </ul>
              <div><a className="btn btn-ink" href={GITHUB}><Github /> Get the code</a></div>
            </div>
            <div className="panel dark">
              <h3 className="h-m">Hosted</h3>
              <ul>
                {['The same router, run for you', 'Nothing to operate or upgrade', 'Move to self-hosted whenever you like', 'A convenience, never a lock-in'].map((t) => <li key={t}><Tick />{t}</li>)}
              </ul>
              <div><Link className="btn btn-route" href="/quickstart/">Start with the quickstart <Arrow /></Link></div>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
