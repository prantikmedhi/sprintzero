import type { Metadata } from 'next';
import { SplitHeading } from '@/components/SplitHeading';
import { Calculator } from '@/components/Calculator';

export const metadata: Metadata = {
  title: 'Savings calculator',
  description: 'Estimate what LLM routing saves from your own traffic, token counts and model prices.',
  alternates: { canonical: '/calculator/' },
  openGraph: { title: 'Savings calculator · SprintZero', description: 'Estimate what LLM routing saves from your own traffic, token counts and model prices.', url: '/calculator/' },
};

export default function CalcPage() {
  return (
    <>
      <section className="ph" style={{ paddingBottom: 'clamp(40px, 5vw, 64px)' }}>
        <div className="wrap ph-grid">
          <div>
            <p className="kicker">Savings calculator</p>
            <SplitHeading as="h1" className="h-xl" immediate>What does your easy traffic cost?</SplitHeading>
          </div>
          <p className="lede" data-reveal>Your number, from your traffic and your prices. Nothing here is a benchmark — move the inputs until they look like your logs, then replay the real thing.</p>
        </div>
      </section>
      <section className="band band-paper" style={{ paddingTop: 'clamp(40px, 5vw, 72px)' }}>
        <div className="wrap"><Calculator /></div>
      </section>
    </>
  );
}
