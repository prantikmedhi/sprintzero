import type { Metadata } from 'next';
import Link from 'next/link';
import { SplitHeading } from '@/components/SplitHeading';
import { CodeTabs } from '@/components/CodeTabs';
import { InstallChip } from '@/components/CopyButton';
import { Toc } from '@/components/Toc';
import { Arrow, Info } from '@/components/Icons';
import { QUICK } from '@/lib/code';

export const metadata: Metadata = {
  title: 'Quickstart',
  description: 'Install SprintZero, run it beside your app, change the base URL, and measure savings before routing live traffic.',
  alternates: { canonical: '/quickstart/' },
  openGraph: { title: 'Quickstart · SprintZero', description: 'Install SprintZero, run it beside your app, change the base URL, and measure savings before routing live traffic.', url: '/quickstart/' },
};

const TOC = [
  { id: 'install', label: 'Install' },
  { id: 'run', label: 'Run the router' },
  { id: 'point', label: 'Point your client' },
  { id: 'measure', label: 'Measure before you route' },
  { id: 'tune', label: 'Tune on your eval set' },
  { id: 'live', label: 'Go live, safely' },
];

const RUN = [
  { id: 'cli', label: 'CLI', file: 'shell', code: `export OPENAI_API_KEY=sk-...
sprintzero serve --port 8080«hl»

# → listening on http://127.0.0.1:8080/v1   dashboard: http://127.0.0.1:8080/` },
  { id: 'docker', label: 'Docker', file: 'shell', code: `docker run -p 8080:8080 \\
  -e OPENAI_API_KEY=sk-... \\
  -v sprintzero:/data \\
  ghcr.io/prantikmedhi/sprintzero«hl»` },
];

const MEASURE = [
  { id: 'replay', label: 'Replay a day of logs', file: 'shell', code: `# No live traffic is touched. Prices every request both ways.
sprintzero replay ./logs/2026-12-12.jsonl«hl»` },
  { id: 'shadow', label: 'Shadow mode', file: 'shell', code: `# Route for real, also call the frontier model, and diff.
sprintzero serve --shadow«hl»` },
];

const TUNE = [
  { id: 'eval', label: 'Eval set', file: 'shell', code: `# 100 labelled prompts from your own domain
sprintzero tune --eval ./evals/support.jsonl«hl»` },
];

const LIVE = [
  { id: 'kill', label: 'Kill switch', file: 'shell', code: `# Pin all traffic to the frontier model. No deploy.
sprintzero pin frontier«hl»

# …and hand the choice back to the router
sprintzero unpin` },
];

function Step({ n, id, title, children }: { n: number; id: string; title: string; children: React.ReactNode }) {
  return (
    <section className="doc-step" id={id}>
      <span className="n">{n}</span>
      <div data-reveal>
        <h2>{title}</h2>
        {children}
      </div>
    </section>
  );
}

export default function Quickstart() {
  return (
    <>
      <section className="ph">
        <div className="wrap ph-grid">
          <div>
            <p className="kicker">Quickstart · about five minutes</p>
            <SplitHeading as="h1" className="h-xl" immediate>From install to first routed call.</SplitHeading>
          </div>
          <div data-reveal style={{ display: 'grid', gap: 20, justifyItems: 'start' }}>
            <p className="lede">Install it, run it next to your app, change your base URL. Then measure what routing would save before you let it touch a live request.</p>
            <InstallChip />
          </div>
        </div>
      </section>

      <section className="band band-paper" style={{ paddingTop: 'clamp(56px, 7vw, 96px)' }}>
        <div className="wrap docs">
          <Toc items={TOC} />
          <div>
            <Step n={1} id="install" title="Install">
              <p>SprintZero is a Python package and a single container. Pick whichever fits how you deploy.</p>
              <InstallChip />
            </Step>
            <Step n={2} id="run" title="Run the router">
              <p>It runs beside your app and holds your provider keys. Prompts don’t have to leave your network.</p>
              <CodeTabs tabs={RUN} group="run" />
            </Step>
            <Step n={3} id="point" title="Point your client">
              <p>SprintZero speaks the OpenAI chat API. Change <code className="inl">base_url</code>, set <code className="inl">model=&quot;auto&quot;</code>, keep everything else.</p>
              <CodeTabs tabs={QUICK} group="point" />
            </Step>
            <Step n={4} id="measure" title="Measure before you route">
              <p>Replay a day of your own logs to see the cost both ways, or run in shadow mode to compare answers on live traffic. Turn routing on once the diff is boring.</p>
              <CodeTabs tabs={MEASURE} group="measure" />
            </Step>
            <Step n={5} id="tune" title="Tune on your eval set">
              <p>Point it at about 100 labelled prompts from your domain. The threshold is tuned against your bar, not a public benchmark.</p>
              <CodeTabs tabs={TUNE} group="tune" />
            </Step>
            <Step n={6} id="live" title="Go live, safely">
              <p>Override a single call with <code className="inl">force_model</code>, or pin everything to the frontier model with the kill switch.</p>
              <CodeTabs tabs={LIVE} group="live" />
              <div className="callout"><Info /><span>Every command has <code className="inl">--help</code>. The router README is the full reference for config, CLI and HTTP endpoints.</span></div>
              <div style={{ marginTop: 32 }}><Link className="btn btn-ink" href="/calculator/">Estimate your savings <Arrow /></Link></div>
            </Step>
          </div>
        </div>
      </section>
    </>
  );
}
