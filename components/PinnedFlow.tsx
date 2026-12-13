'use client';
import { useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { gsap, ScrollTrigger, useGSAP } from '@/lib/gsap';

const STEPS = [
  {
    key: 'Score',
    title: 'Score the request',
    body: 'The router reads each request — length, tools, code, customer tier — and scores how hard it is. No model call, so it stays under 50 ms.',
    chips: ['length', 'tools', 'code', 'customer tier'],
  },
  {
    key: 'Route',
    title: 'Send it down the right track',
    body: 'Easy work goes to a small fast model. Hard or risky work goes to the frontier model. The caller never knows which answered.',
    chips: ['model="auto"', 'force_model', 'kill switch'],
  },
  {
    key: 'Check',
    title: 'Check the cheap answer',
    body: 'In cascade mode the cheap answer is scored first. If it fails the bar, the request quietly escalates and retries.',
    chips: ['cascade mode', 'your eval bar', 'silent retry'],
  },
  {
    key: 'Log',
    title: 'Log what it cost',
    body: 'Every request lands in the trace table with its features, model, tokens, cost and latency — so savings are a number, not a claim.',
    chips: ['features', 'model', 'tokens', 'cost', 'latency'],
  },
];

const ease = [0.23, 1, 0.32, 1] as const;
const enter = { initial: { opacity: 0, y: 14, scale: 0.98 }, animate: { opacity: 1, y: 0, scale: 1 }, exit: { opacity: 0, y: -10, scale: 0.98 }, transition: { duration: 0.45, ease } };

function ScoreArt() {
  const feats = [['length', 0.62], ['tools', 0.4], ['code', 0.92], ['tier', 0.7]] as const;
  return (
    <motion.svg viewBox="0 0 480 480" {...enter}>
      <rect x="60" y="70" width="360" height="96" rx="20" fill="#fff" stroke="#dde3ea" />
      <text x="84" y="108" fontFamily="var(--font-mono)" fontSize="13" fill="#59616c">POST /v1/chat/completions</text>
      <text x="84" y="138" fontFamily="var(--font-display)" fontWeight="700" fontSize="20" fill="#07080b" letterSpacing="-0.6">Refactor the auth middleware…</text>
      {feats.map(([k, val], i) => (
        <g key={k} transform={`translate(60 ${210 + i * 46})`}>
          <text y="14" fontFamily="var(--font-mono)" fontSize="13" fill="#2b313a">{k}</text>
          <rect x="90" y="2" width="270" height="14" rx="7" fill="#e8edf2" />
          <motion.rect x="90" y="2" height="14" rx="7" fill="#1766c4" initial={{ width: 0 }} animate={{ width: 270 * val }} transition={{ duration: 0.9, delay: 0.15 + i * 0.1, ease }} />
        </g>
      ))}
      <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.7, duration: 0.4 }}>
        <text x="60" y="430" fontFamily="var(--font-mono)" fontSize="13" fill="#59616c">difficulty</text>
        <text x="420" y="436" textAnchor="end" fontFamily="var(--font-display)" fontWeight="700" fontSize="40" fill="#07080b" letterSpacing="-2">0.81</text>
      </motion.g>
    </motion.svg>
  );
}

function RouteArt() {
  const d = 'M40 300 H150 L250 170 H330';
  return (
    <motion.svg viewBox="0 0 480 480" {...enter}>
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path d="M330 170 C380 170 380 110 440 110" stroke="#07080b" strokeWidth="6" strokeDasharray="2 12" />
        <path d="M330 170 C380 170 380 250 440 250" stroke="#6fb5fc" strokeWidth="6" strokeDasharray="2 12" />
        <path d="M300 214 A110 110 0 0 1 158 344" stroke="#07080b" strokeWidth="34" opacity=".92" />
        <path d="M132 258 A110 110 0 0 1 270 128" stroke="#07080b" strokeWidth="34" opacity=".92" />
        <motion.path d={d} stroke="#1766c4" strokeWidth="34" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease }} />
      </g>
      <circle r="9" fill="#fff" stroke="#1766c4" strokeWidth="3">
        <animateMotion dur="2.4s" repeatCount="indefinite" path={d} keyPoints="0;1" keyTimes="0;1" calcMode="spline" keySplines="0.65 0 0.35 1" />
      </circle>
      <text x="444" y="96" textAnchor="end" fontFamily="var(--font-mono)" fontSize="13" fill="#07080b">frontier</text>
      <text x="444" y="280" textAnchor="end" fontFamily="var(--font-mono)" fontSize="13" fill="#1766c4">small model</text>
      <text x="40" y="340" fontFamily="var(--font-mono)" fontSize="13" fill="#59616c">enters low</text>
    </motion.svg>
  );
}

function CheckArt() {
  return (
    <motion.svg viewBox="0 0 480 480" {...enter}>
      <g fontFamily="var(--font-mono)" fontSize="13">
        <rect x="40" y="70" width="170" height="80" rx="18" fill="#e9f3ff" />
        <text x="62" y="104" fill="#1766c4">small model</text>
        <text x="62" y="128" fill="#2b313a">draft answer</text>
        <path d="M210 110 H262" stroke="#07080b" strokeWidth="2" markerEnd="url(#ah)" />
        <motion.g initial={{ rotate: -45, opacity: 0 }} animate={{ rotate: 0, opacity: 1 }} transition={{ duration: 0.6, ease }} style={{ transformOrigin: '320px 110px' }}>
          <rect x="280" y="70" width="80" height="80" rx="14" fill="#07080b" transform="rotate(45 320 110)" />
        </motion.g>
        <text x="320" y="115" textAnchor="middle" fill="#fff">bar?</text>
        <path d="M320 168 V240" stroke="#c22c2c" strokeWidth="2" strokeDasharray="4 6" markerEnd="url(#ah2)" />
        <text x="334" y="210" fill="#c22c2c">fails</text>
        <path d="M378 110 H416" stroke="#18794e" strokeWidth="2" />
        <motion.g initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.45, duration: 0.5, ease }}>
          <rect x="220" y="258" width="200" height="80" rx="18" fill="#07080b" />
          <text x="242" y="292" fill="#fff">frontier model</text>
          <text x="242" y="316" fill="#9aa4b2">quiet retry</text>
        </motion.g>
        <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.3 }}>
          <circle cx="440" cy="110" r="18" fill="#18794e" />
          <path d="M432 110 l6 6 l10 -12" stroke="#fff" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <text x="440" y="160" textAnchor="middle" fill="#18794e">passes</text>
        </motion.g>
        <text x="40" y="420" fill="#59616c">the caller only ever sees one answer</text>
      </g>
      <defs>
        <marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#07080b" /></marker>
        <marker id="ah2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#c22c2c" /></marker>
      </defs>
    </motion.svg>
  );
}

function LogArt() {
  const rows = [
    ['small', '412', '$0.0001', '#6fb5fc'],
    ['small', '96', '$0.0000', '#6fb5fc'],
    ['frontier', '6,880', '$0.0412', '#07080b'],
    ['mid', '1,204', '$0.0021', '#1766c4'],
    ['small', '233', '$0.0001', '#6fb5fc'],
  ];
  return (
    <motion.svg viewBox="0 0 480 480" {...enter}>
      <g fontFamily="var(--font-mono)" fontSize="13">
        <rect x="40" y="70" width="400" height="44" rx="12" fill="#e8edf2" />
        <text x="62" y="97" fill="#59616c">model</text>
        <text x="270" y="97" fill="#59616c" textAnchor="end">tokens</text>
        <text x="418" y="97" fill="#59616c" textAnchor="end">cost</text>
        {rows.map((r, i) => (
          <motion.g key={i} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 + i * 0.08, duration: 0.45, ease }}>
            <rect x="40" y={124 + i * 52} width="400" height="44" rx="12" fill="#fff" stroke="#dde3ea" />
            <circle cx="66" cy={146 + i * 52} r="6" fill={r[3]} />
            <text x="82" y={151 + i * 52} fill="#07080b">{r[0]}</text>
            <text x="270" y={151 + i * 52} fill="#2b313a" textAnchor="end">{r[1]}</text>
            <text x="418" y={151 + i * 52} fill="#07080b" textAnchor="end">{r[2]}</text>
          </motion.g>
        ))}
        <text x="40" y="430" fill="#59616c">sample rows</text>
      </g>
    </motion.svg>
  );
}

const ARTS = [ScoreArt, RouteArt, CheckArt, LogArt];

export function PinnedFlow() {
  const root = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);

  useGSAP(
    () => {
      const steps = gsap.utils.toArray<HTMLElement>('.flow-step', root.current);
      steps.forEach((s, i) =>
        ScrollTrigger.create({
          trigger: s,
          start: 'top 55%',
          end: 'bottom 55%',
          onToggle: (self) => self.isActive && setActive(i),
        })
      );
      gsap.fromTo(bar.current, { scaleX: 0 }, {
        scaleX: 1,
        ease: 'none',
        scrollTrigger: { trigger: root.current, start: 'top 60%', end: 'bottom 60%', scrub: true },
      });
    },
    { scope: root }
  );

  const Art = ARTS[active];
  return (
    <div className="flow" ref={root}>
      <div className="flow-visual" aria-hidden>
        <span className="stage-label">step {active + 1} of 4 · <b>{STEPS[active].key}</b></span>
        <AnimatePresence mode="wait">
          <Art key={active} />
        </AnimatePresence>
        <div style={{ position: 'absolute', left: 24, right: 24, bottom: 22, height: 3, borderRadius: 3, background: 'var(--paper-2)', overflow: 'hidden' }}>
          <div ref={bar} style={{ height: '100%', background: 'var(--route)', transformOrigin: 'left' }} />
        </div>
      </div>
      <div className="flow-steps">
        {STEPS.map((s, i) => (
          <article key={s.key} className={`flow-step${i === active ? ' is-active' : ''}`}>
            <span className="tag">{s.key}</span>
            <h3 className="h-m">{s.title}</h3>
            <p>{s.body}</p>
            <ul>{s.chips.map((c) => <li key={c}>{c}</li>)}</ul>
          </article>
        ))}
      </div>
    </div>
  );
}
