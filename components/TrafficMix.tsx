'use client';
import { useMemo, useState } from 'react';
import { LayoutGroup, motion } from 'framer-motion';
import { REQUESTS, TIERS, type Tier } from '@/lib/samples';

const spring = { type: 'spring' as const, duration: 0.6, bounce: 0.14 };
const ORDER: Tier[] = ['small', 'mid', 'frontier'];

export function TrafficMix() {
  const [routed, setRouted] = useState(true);

  const lanes = useMemo(() => {
    if (!routed) return [{ tier: 'frontier' as Tier, items: REQUESTS }];
    return ORDER.map((t) => ({ tier: t, items: REQUESTS.filter((r) => r.tier === t) }));
  }, [routed]);

  const unrouted = REQUESTS.length * TIERS.frontier.rel;
  const routedCost = REQUESTS.reduce((s, r) => s + TIERS[r.tier].rel, 0);
  const pct = Math.round((routedCost / unrouted) * 100);

  return (
    <div className="mix">
      <div className="mix-bar">
        <div className="seg" role="group" aria-label="Compare routing">
          {[
            { v: false, l: 'Without a router' },
            { v: true, l: 'With SprintZero' },
          ].map((o) => (
            <button key={o.l} type="button" aria-pressed={routed === o.v} onClick={() => setRouted(o.v)}>
              {routed === o.v && <motion.span layoutId="mix-thumb" className="thumb" transition={spring} />}
              <span>{o.l}</span>
            </button>
          ))}
        </div>
        <div className="mono" style={{ fontSize: 14, color: 'var(--ink-2)' }}>
          Spend on this mix:{' '}
          <motion.b key={String(routed)} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }} style={{ color: routed ? 'var(--route)' : 'var(--ink)' }}>
            {routed ? `${pct}%` : '100%'}
          </motion.b>{' '}
          of all-frontier
        </div>
      </div>

      <LayoutGroup>
        <div className="lanes">
          {lanes.map(({ tier, items }) => (
            <motion.div layout key={routed ? tier : 'all'} className="lane" transition={spring}>
              <motion.div layout="position" className="lane-h">
                <b style={{ ['--c' as string]: TIERS[tier].color }}><i />{routed ? TIERS[tier].label : 'Frontier model, for everything'}</b>
                <span>{routed ? TIERS[tier].note : 'Every request pays the top price'}</span>
                <span className="cost">{items.length} requests · ×{(items.length * TIERS[tier].rel).toFixed(2)} cost</span>
              </motion.div>
              <div className="chips">
                {items.map((r) => (
                  <motion.span layoutId={r.id} key={r.id} className="chip" transition={spring}>
                    <i style={{ ['--c' as string]: TIERS[r.tier].color }}>{r.tier[0]}</i>
                    {r.text}
                  </motion.span>
                ))}
              </div>
            </motion.div>
          ))}
        </div>
      </LayoutGroup>

      <div className="mix-foot">
        <span>Example traffic. Cost is relative to one frontier call, using illustrative price ratios (small ×0.06, mid ×0.3).</span>
        <a href="/calculator/" className="route" style={{ fontWeight: 600 }}>Run your own numbers →</a>
      </div>
    </div>
  );
}
