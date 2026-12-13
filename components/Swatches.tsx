'use client';
import { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';

const SW = [
  { hex: '#07080B', name: 'Ground' },
  { hex: '#F1F4F7', name: 'Ring' },
  { hex: '#6FB5FC', name: 'Route, on dark' },
  { hex: '#1766C4', name: 'Route, on light' },
];

export function Swatches() {
  const [copied, setCopied] = useState<string | null>(null);
  const copy = async (hex: string) => {
    try { await navigator.clipboard.writeText(hex); setCopied(hex); setTimeout(() => setCopied(null), 1400); } catch { /* refused */ }
  };
  return (
    <div className="swatches">
      {SW.map((s) => (
        <button key={s.hex} type="button" className="sw" onClick={() => copy(s.hex)} aria-label={`Copy ${s.name} ${s.hex}`}>
          <span className="chip-c" style={{ background: s.hex }} />
          <b>
            <AnimatePresence mode="wait" initial={false}>
              <motion.span key={copied === s.hex ? 'c' : 'h'} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.16 }} style={{ display: 'inline-block' }}>
                {copied === s.hex ? 'Copied' : s.hex}
              </motion.span>
            </AnimatePresence>
          </b>
          <span>{s.name}</span>
        </button>
      ))}
    </div>
  );
}
