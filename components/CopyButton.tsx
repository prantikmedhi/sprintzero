'use client';
import { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Check, Copy } from './Icons';

export function CopyButton({ text, label = 'Copy to clipboard' }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  const onClick = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      window.setTimeout(() => setDone(false), 1600);
    } catch {
      /* Clipboard refused (sandboxed frame): leave the text selectable. */
    }
  };
  return (
    <button type="button" className="copy" onClick={onClick} aria-label={done ? 'Copied' : label}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span
          key={done ? 'done' : 'copy'}
          initial={{ opacity: 0, scale: 0.6, filter: 'blur(3px)' }}
          animate={{ opacity: 1, scale: 1, filter: 'blur(0px)' }}
          exit={{ opacity: 0, scale: 0.6, filter: 'blur(3px)' }}
          transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
          style={{ display: 'grid' }}
        >
          {done ? <Check /> : <Copy />}
        </motion.span>
      </AnimatePresence>
      <span className="sr-only" aria-live="polite">{done ? 'Copied' : ''}</span>
    </button>
  );
}

export function InstallChip({ cmd = 'pip install sprintzero' }: { cmd?: string }) {
  return (
    <span className="cmd">
      <span className="prompt">$</span>
      <span>{cmd}</span>
      <CopyButton text={cmd} label={`Copy “${cmd}”`} />
    </span>
  );
}
