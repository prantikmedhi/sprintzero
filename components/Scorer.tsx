'use client';
import { useState } from 'react';
import { animate, motion, useMotionValue, useTransform } from 'framer-motion';
import { useEffect } from 'react';

const W = { length: 0.2, tools: 0.15, code: 0.25, reasoning: 0.2, tier: 0.15, turns: 0.05 } as const;
type F = Record<keyof typeof W, number>;

const REQS: { id: string; title: string; meta: string; f: F }[] = [
  { id: 'a', title: 'Summarise this ticket', meta: '180 tokens · no tools · free tier', f: { length: 0.15, tools: 0, code: 0, reasoning: 0, tier: 0, turns: 0.08 } },
  { id: 'b', title: 'Draft a reply with order lookup', meta: '900 tokens · 1 tool · free tier', f: { length: 0.34, tools: 0.55, code: 0, reasoning: 0, tier: 0, turns: 0.17 } },
  { id: 'c', title: 'Explain this 300-line diff', meta: '3.1k tokens · no tools · free tier', f: { length: 0.62, tools: 0, code: 1, reasoning: 0, tier: 0, turns: 0.08 } },
  { id: 'd', title: 'Refactor 2,000 lines of auth middleware', meta: '22k tokens · 3 tools · enterprise', f: { length: 1, tools: 0.95, code: 1, reasoning: 1, tier: 1, turns: 0.08 } },
];
const LABEL: Record<keyof F, string> = { length: 'Length', tools: 'Tools', code: 'Code', reasoning: 'Reasoning words', tier: 'Customer tier', turns: 'Turns' };

function Num({ value }: { value: number }) {
  const mv = useMotionValue(value);
  const text = useTransform(mv, (v) => v.toFixed(2));
  useEffect(() => { const c = animate(mv, value, { duration: 0.5, ease: [0.23, 1, 0.32, 1] }); return c.stop; }, [value, mv]);
  return <motion.span>{text}</motion.span>;
}

export function Scorer() {
  const [sel, setSel] = useState('c');
  const [cut, setCut] = useState(0.2);
  const r = REQS.find((x) => x.id === sel)!;
  const score = (Object.keys(W) as (keyof F)[]).reduce((s, k) => s + W[k] * r.f[k], 0);
  const frontier = score >= cut;
  const ease = [0.23, 1, 0.32, 1] as const;

  return (
    <div className="scorer">
      <div className="req-list" role="group" aria-label="Pick a request">
        {REQS.map((x) => (
          <button key={x.id} type="button" className="req" aria-pressed={x.id === sel} onClick={() => setSel(x.id)}>
            <b>{x.title}</b>
            <span>{x.meta}</span>
          </button>
        ))}
        <p className="note">Example requests, scored with the router’s default weights and threshold. `sprintzero tune` fits the threshold to your eval set.</p>
      </div>
      <div className="panel score-out">
        {(Object.keys(W) as (keyof F)[]).map((k) => (
          <div className="feat" key={k}>
            <span>{LABEL[k]} <span className="muted mono" style={{ fontSize: 12 }}>×{W[k]}</span></span>
            <div className="track"><motion.div className="fill" animate={{ scaleX: r.f[k] }} initial={false} transition={{ duration: 0.6, ease }} /></div>
            <span className="v"><Num value={r.f[k]} /></span>
          </div>
        ))}
        <div className="gauge">
          <div>
            <div className="mono muted" style={{ fontSize: 13, marginBottom: 8 }}>difficulty score</div>
            <div className="num"><Num value={score} /></div>
          </div>
          <motion.span key={String(frontier)} className={`dest ${frontier ? 'frontier' : 'small'}`} initial={{ opacity: 0, scale: 0.94 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.25, ease }}>
            <i /> {frontier ? 'Frontier model' : 'Small model'}
          </motion.span>
        </div>
        <div>
          <div className="thresh">
            <span className="cut" style={{ left: `${cut * 100}%` }} />
            <motion.span className="needle" animate={{ left: `${score * 100}%` }} transition={{ type: 'spring', duration: 0.6, bounce: 0.18 }} />
          </div>
          <div className="thresh-l"><span>0 · easy</span><span>hard · 1</span></div>
        </div>
        <div className="field" style={{ borderBottom: 0, paddingBottom: 0 }}>
          <label htmlFor="cut">Escalation threshold</label>
          <span className="mono" style={{ textAlign: 'right' }}>{cut.toFixed(2)}</span>
          <input id="cut" type="range" min={0.1} max={0.9} step={0.01} value={cut} style={{ ['--p' as string]: `${((cut - 0.1) / 0.8) * 100}%` }} onChange={(e) => setCut(+e.target.value)} />
        </div>
      </div>
    </div>
  );
}
