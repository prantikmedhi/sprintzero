'use client';
import { useEffect, useMemo, useState } from 'react';
import { animate, motion, useMotionValue, useTransform } from 'framer-motion';
import { Mark } from './Logo';

type S = { reqs: number; tin: number; tout: number; share: number; esc: number; fIn: number; fOut: number; sIn: number; sOut: number };

const DEFAULTS: S = { reqs: 200000, tin: 1200, tout: 300, share: 60, esc: 8, fIn: 3, fOut: 15, sIn: 0.15, sOut: 0.6 };
const PRESETS: { id: string; label: string; v: Partial<S> }[] = [
  { id: 'support', label: 'Support desk', v: { reqs: 120000, tin: 900, tout: 220, share: 75, esc: 6 } },
  { id: 'mixed', label: 'Mixed product', v: { reqs: 200000, tin: 1200, tout: 300, share: 60, esc: 8 } },
  { id: 'code', label: 'Coding assistant', v: { reqs: 60000, tin: 6000, tout: 900, share: 35, esc: 12 } },
];
const KEY = 'sz-calc-v1';

const usd = (n: number) => n >= 1000 ? `$${Math.round(n).toLocaleString('en-US')}` : `$${n.toFixed(2)}`;

function Money({ value, className }: { value: number; className?: string }) {
  const mv = useMotionValue(value);
  const t = useTransform(mv, usd);
  useEffect(() => { const c = animate(mv, value, { duration: 0.6, ease: [0.23, 1, 0.32, 1] }); return c.stop; }, [value, mv]);
  return <motion.span className={className}>{t}</motion.span>;
}

function Field({ id, label, unit, value, onChange, min, max, step, hint, slider }: {
  id: keyof S; label: string; unit: string; value: number; onChange: (k: keyof S, v: number) => void;
  min: number; max: number; step: number; hint?: string; slider?: boolean;
}) {
  const p = ((value - min) / (max - min)) * 100;
  return (
    <div className="field">
      <label htmlFor={`f-${id}`}>{label}</label>
      <span className="num-in">
        <input id={`f-${id}`} inputMode="decimal" type="number" min={min} max={max} step={step} value={value}
          onChange={(e) => onChange(id, e.target.value === '' ? 0 : Math.max(0, +e.target.value))} />
        <span className="u">{unit}</span>
      </span>
      {slider && (
        <input type="range" aria-label={`${label} slider`} min={min} max={max} step={step} value={Math.min(max, value)}
          style={{ ['--p' as string]: `${Math.min(100, p)}%` }} onChange={(e) => onChange(id, +e.target.value)} />
      )}
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

export function Calculator() {
  const [s, setS] = useState<S>(DEFAULTS);
  const [preset, setPreset] = useState<string | null>('mixed');

  useEffect(() => {
    try { const raw = localStorage.getItem(KEY); if (raw) { setS({ ...DEFAULTS, ...JSON.parse(raw) }); setPreset(null); } } catch { /* storage unavailable */ }
  }, []);
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* ignore */ } }, [s]);

  const set = (k: keyof S, v: number) => { setS((o) => ({ ...o, [k]: v })); setPreset(null); };

  const r = useMemo(() => {
    const month = s.reqs * 30;
    const cf = (s.tin * s.fIn + s.tout * s.fOut) / 1e6;
    const cs = (s.tin * s.sIn + s.tout * s.sOut) / 1e6;
    const sh = Math.min(100, s.share) / 100;
    const e = Math.min(100, s.esc) / 100;
    const without = month * cf;
    const smallSpend = month * sh * cs;
    const escSpend = month * sh * e * cf;
    const frontierSpend = month * (1 - sh) * cf;
    const withR = smallSpend + escSpend + frontierSpend;
    const save = without - withR;
    return { without, withR, smallSpend, escSpend, frontierSpend, save, pct: without > 0 ? (save / without) * 100 : 0 };
  }, [s]);

  const w = (n: number) => `${r.without > 0 ? (n / r.without) * 100 : 0}%`;
  const spring = { type: 'spring' as const, duration: 0.6, bounce: 0.1 };

  return (
    <div className="calc">
      <div className="panel calc-in">
        <h3>Start from an example mix</h3>
        <div className="presets" role="group" aria-label="Example mixes">
          {PRESETS.map((p) => (
            <button key={p.id} type="button" aria-pressed={preset === p.id} onClick={() => { setS((o) => ({ ...o, ...p.v })); setPreset(p.id); }}>{p.label}</button>
          ))}
          <button type="button" aria-pressed={false} onClick={() => { setS(DEFAULTS); setPreset('mixed'); }}>Reset</button>
        </div>

        <h3>Your traffic</h3>
        <Field id="reqs" label="Requests per day" unit="req" value={s.reqs} onChange={set} min={1000} max={2000000} step={1000} slider />
        <Field id="tin" label="Average input tokens" unit="tok" value={s.tin} onChange={set} min={50} max={20000} step={50} />
        <Field id="tout" label="Average output tokens" unit="tok" value={s.tout} onChange={set} min={10} max={8000} step={10} />
        <Field id="share" label="Share the small model can take" unit="%" value={s.share} onChange={set} min={0} max={100} step={1} slider hint="Replay a day of logs to get your real figure." />
        <Field id="esc" label="Cascade escalation rate" unit="%" value={s.esc} onChange={set} min={0} max={100} step={1} slider hint="Of the requests sent small, how many fail the bar and retry on the frontier model." />

        <h3>Prices per million tokens</h3>
        <Field id="fIn" label="Frontier · input" unit="$" value={s.fIn} onChange={set} min={0} max={100} step={0.01} />
        <Field id="fOut" label="Frontier · output" unit="$" value={s.fOut} onChange={set} min={0} max={200} step={0.01} />
        <Field id="sIn" label="Small · input" unit="$" value={s.sIn} onChange={set} min={0} max={20} step={0.01} />
        <Field id="sOut" label="Small · output" unit="$" value={s.sOut} onChange={set} min={0} max={50} step={0.01} />
        <p className="note">Prices start as examples. Enter your provider’s current rates.</p>
      </div>

      <div className="calc-out">
        <div className="big-save" aria-live="polite">
          <svg className="bgm" viewBox="0 0 120 120" aria-hidden><g fill="none" strokeWidth="12" strokeLinecap="round"><path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke="#fff" /><path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke="#fff" /><path d="M10 80 H36 L62 42 H110" stroke="#6fb5fc" /></g></svg>
          <span className="lab">Estimated monthly saving</span>
          <Money value={Math.max(0, r.save)} className="val" />
          <span className="sub"><b>{r.pct.toFixed(0)}% lower</b> spend · {usd(Math.max(0, r.save) * 12)} a year</span>
        </div>
        <div className="panel bars">
          <div className="bar-row">
            <div className="top"><span>All traffic on the frontier model</span><Money value={r.without} /></div>
            <div className="bar-track"><motion.div style={{ background: 'var(--ink)' }} animate={{ width: '100%' }} initial={false} /></div>
          </div>
          <div className="bar-row">
            <div className="top"><span>With SprintZero</span><Money value={r.withR} /></div>
            <div className="bar-track">
              <motion.div style={{ background: 'var(--route-soft)' }} animate={{ width: w(r.smallSpend) }} transition={spring} initial={false} />
              <motion.div style={{ background: 'var(--warn)' }} animate={{ width: w(r.escSpend) }} transition={spring} initial={false} />
              <motion.div style={{ background: 'var(--ink)' }} animate={{ width: w(r.frontierSpend) }} transition={spring} initial={false} />
            </div>
          </div>
          <div className="mix-foot" style={{ gap: 18, justifyContent: 'start' }}>
            <span><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 10, background: 'var(--route-soft)', marginRight: 6 }} />small {usd(r.smallSpend)}</span>
            <span><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 10, background: 'var(--warn)', marginRight: 6 }} />escalations {usd(r.escSpend)}</span>
            <span><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 10, background: 'var(--ink)', marginRight: 6 }} />frontier {usd(r.frontierSpend)}</span>
          </div>
        </div>
        <div className="panel panel-paper" style={{ display: 'flex', gap: 18, alignItems: 'center' }}>
          <Mark size={44} />
          <p className="body-s" style={{ color: 'var(--ink-2)' }}>
            Monthly = requests × 30 × cost per request. Escalated requests pay for both calls. Routing overhead is under 50 ms and adds no model spend.
          </p>
        </div>
      </div>
    </div>
  );
}
