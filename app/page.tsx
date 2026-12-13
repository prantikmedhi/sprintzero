import Link from 'next/link';
import { SplitHeading } from '@/components/SplitHeading';
import { InstallChip } from '@/components/CopyButton';
import { TrafficMix } from '@/components/TrafficMix';
import { PinnedFlow } from '@/components/PinnedFlow';
import { CodeTabs } from '@/components/CodeTabs';
import { Mark } from '@/components/Logo';
import { Arrow, Eye, Target, Receipt, Shuffle, Server, Scale, Github } from '@/components/Icons';
import { QUICK } from '@/lib/code';
import { GITHUB } from '@/lib/nav';
import { HeroScene } from '@/components/HeroSceneLazy';

const TRUST = [
  { icon: Eye, title: 'Shadow mode', body: 'Route for real while also calling the frontier model, and compare. Turn routing on only once the diff is boring.' },
  { icon: Target, title: 'Your own eval set', body: 'Point it at 100 labelled prompts from your domain. The router tunes against your bar, not a public benchmark.' },
  { icon: Receipt, title: 'Per-request cost', body: 'Every call carries what it cost and what it would have cost. The dashboard is arithmetic, not estimation.' },
  { icon: Shuffle, title: 'Provider failover', body: 'A rate-limited or down provider fails over automatically instead of surfacing as a 429 in your app.' },
  { icon: Server, title: 'Self-hostable', body: 'One container, your infrastructure, your keys. Nothing about your prompts has to leave your network.' },
  { icon: Scale, title: 'MIT licensed', body: 'Read it, fork it, run it in production. The hosted version is a convenience, never a lock-in.' },
];

export default function Home() {
  return (
    <>
      <section className="hero">
        <div className="hero-grid" />
        <div className="hero-glow" />
        <HeroScene />
        <div className="wrap">
          <div className="hero-copy">
            <p className="kicker">Open-source LLM router</p>
            <SplitHeading as="h1" className="h-xl" immediate delay={0.1}>
              Most requests are easy. <span className="l2">Stop paying frontier prices.</span>
            </SplitHeading>
            <p className="lede" data-reveal>
              SprintZero sits in front of your models and sends each request to the cheapest one that can actually answer it. Your app changes one line — the base URL.
            </p>
            <div className="hero-cta" data-reveal>
              <Link className="btn btn-ink" href="/quickstart/">Get started <Arrow /></Link>
              <InstallChip />
            </div>
          </div>
        </div>
        <div className="wrap hero-foot">
          <span className="scroll-cue"><i />Scroll</span>
          <span>Every request enters low and leaves on the track that can answer it.</span>
        </div>
      </section>

      <section className="facts" aria-label="At a glance">
        <div className="wrap" data-reveal="stagger">
          <div className="fact"><b>&lt;50 ms</b><span>routing overhead, by design — no model call to classify</span></div>
          <div className="fact"><b>1 line</b><span>to adopt: swap the base URL, keep your existing client</span></div>
          <div className="fact"><b>MIT</b><span>licensed, self-hostable, one container</span></div>
          <div className="fact"><Link href="/calculator/"><b>Your %</b><span>lower spend — estimate it from your own traffic →</span></Link></div>
        </div>
      </section>

      <section className="band">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">The problem</p>
              <SplitHeading className="h-l">Your traffic is not uniform. Your bill is.</SplitHeading>
            </div>
            <p className="lede" data-reveal>A summary and a 2,000-line refactor should not cost the same, and today they do. Flip the switch to see where each request would go.</p>
          </div>
          <div data-reveal><TrafficMix /></div>
        </div>
      </section>

      <section className="band band-paper" id="how">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">How it works</p>
              <SplitHeading className="h-l">One decision, before every call.</SplitHeading>
            </div>
            <p className="lede" data-reveal>Four steps run in the request path. Only the first one is in the way, and it never calls a model.</p>
          </div>
          <PinnedFlow />
          <div style={{ marginTop: 48 }} data-reveal>
            <Link className="btn btn-ghost" href="/how-it-works/">Go deeper: scoring, cascades and traces <Arrow /></Link>
          </div>
        </div>
      </section>

      <section className="band" id="start">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">Integration</p>
              <SplitHeading className="h-l">Change the base URL. That’s the integration.</SplitHeading>
            </div>
            <p className="lede" data-reveal>SprintZero speaks the OpenAI chat API, so every client library already works.</p>
          </div>
          <div className="split">
            <div data-reveal><CodeTabs tabs={QUICK} group="home" /></div>
            <div className="split-side" data-reveal="stagger">
              <div>
                <h3 className="h-s">Nothing else moves</h3>
                <p>Your prompts, your client, your error handling, your streaming — all unchanged. Set <code>model=&quot;auto&quot;</code> to hand the choice to the router, or name a model to bypass it entirely.</p>
              </div>
              <div>
                <h3 className="h-s">Escape hatches</h3>
                <p>A per-request <code>force_model</code> override and a global kill switch that pins all traffic to the frontier model. You can always turn routing off without a deploy.</p>
              </div>
              <div><Link className="btn btn-ghost" href="/quickstart/">Full quickstart <Arrow /></Link></div>
            </div>
          </div>
        </div>
      </section>

      <section className="band band-paper" id="why">
        <div className="wrap">
          <div className="sh">
            <div>
              <p className="kicker">Trust</p>
              <SplitHeading className="h-l">Built to be trusted in a request path.</SplitHeading>
            </div>
            <p className="lede" data-reveal>A router that saves money and quietly degrades answers is worse than no router. These are the parts that keep it honest.</p>
          </div>
          <div className="trust" data-reveal="stagger">
            {TRUST.map(({ icon: Icon, title, body }) => (
              <div className="trust-item" key={title}>
                <span className="ic"><Icon /></span>
                <div><h3 className="h-s">{title}</h3><p>{body}</p></div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="cta-band" style={{ background: '#fff' }}>
        <div className="mark-bg" data-parallax="18"><Mark size={900} /></div>
        <div className="wrap">
          <p className="kicker">Before you route a single live request</p>
          <SplitHeading className="h-l">Find out what your easy traffic costs you.</SplitHeading>
          <p className="lede" data-reveal>Point SprintZero at a day of your own logs and it will tell you, before you route a single live request.</p>
          <div className="hero-cta" data-reveal>
            <a className="btn btn-ink" href={GITHUB}><Github /> Read the docs</a>
            <Link className="btn btn-ghost" href="/calculator/">Open the calculator <Arrow /></Link>
          </div>
        </div>
      </section>
    </>
  );
}
