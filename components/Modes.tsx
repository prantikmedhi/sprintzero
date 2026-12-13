'use client';
import { motion } from 'framer-motion';

const loop = { duration: 3.2, repeat: Infinity, ease: [0.65, 0, 0.35, 1] as const, repeatDelay: 0.4 };

export function Modes() {
  return (
    <div className="modes">
      <div className="panel mode">
        <h3 className="h-s">Direct</h3>
        <svg viewBox="0 0 420 200" aria-label="Request scored, then sent straight to one model">
          <g fontFamily="var(--font-mono)" fontSize="12">
            <rect x="10" y="80" width="80" height="40" rx="12" fill="#f1f4f7" /><text x="50" y="104" textAnchor="middle" fill="#2b313a">request</text>
            <rect x="150" y="80" width="80" height="40" rx="12" fill="#07080b" /><text x="190" y="104" textAnchor="middle" fill="#fff">score</text>
            <path d="M90 100 H150" stroke="#c9d1db" strokeWidth="2" />
            <path d="M230 100 C270 100 270 50 310 50" stroke="#c9d1db" strokeWidth="2" fill="none" />
            <path d="M230 100 C270 100 270 150 310 150" stroke="#c9d1db" strokeWidth="2" fill="none" />
            <rect x="310" y="30" width="100" height="40" rx="12" fill="#07080b" /><text x="360" y="54" textAnchor="middle" fill="#fff">frontier</text>
            <rect x="310" y="130" width="100" height="40" rx="12" fill="#e9f3ff" /><text x="360" y="154" textAnchor="middle" fill="#1766c4">small</text>
          </g>
          <motion.circle r="7" fill="#1766c4" animate={{ cx: [50, 190, 260, 310], cy: [100, 100, 140, 150], opacity: [0, 1, 1, 0] }} transition={loop} />
        </svg>
        <p>Score once, call once. Lowest latency; the threshold is your safety margin.</p>
      </div>
      <div className="panel mode">
        <h3 className="h-s">Cascade</h3>
        <svg viewBox="0 0 420 200" aria-label="Small model answers first; if the answer fails the bar, the request escalates to the frontier model">
          <g fontFamily="var(--font-mono)" fontSize="12">
            <rect x="10" y="130" width="80" height="40" rx="12" fill="#f1f4f7" /><text x="50" y="154" textAnchor="middle" fill="#2b313a">request</text>
            <rect x="130" y="130" width="90" height="40" rx="12" fill="#e9f3ff" /><text x="175" y="154" textAnchor="middle" fill="#1766c4">small</text>
            <rect x="260" y="130" width="60" height="40" rx="12" fill="#07080b" /><text x="290" y="154" textAnchor="middle" fill="#fff">bar</text>
            <rect x="300" y="30" width="110" height="40" rx="12" fill="#07080b" /><text x="355" y="54" textAnchor="middle" fill="#fff">frontier</text>
            <path d="M90 150 H130 M220 150 H260" stroke="#c9d1db" strokeWidth="2" />
            <path d="M290 130 V90 C290 70 300 60 320 60" stroke="#c22c2c" strokeWidth="2" strokeDasharray="4 5" fill="none" />
            <text x="300" y="108" fill="#c22c2c">fails → escalate</text>
            <path d="M320 150 H410" stroke="#18794e" strokeWidth="2" /><text x="410" y="140" textAnchor="end" fill="#18794e">passes</text>
          </g>
          <motion.circle r="7" fill="#1766c4" animate={{ cx: [50, 175, 290, 290, 355], cy: [150, 150, 150, 70, 50], opacity: [0, 1, 1, 1, 0] }} transition={{ ...loop, duration: 3.8 }} />
        </svg>
        <p>Try cheap first, check the answer against your bar, escalate quietly when it misses. The caller sees one answer.</p>
      </div>
    </div>
  );
}
