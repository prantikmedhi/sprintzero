'use client';
import { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CopyButton } from './CopyButton';
import { highlight } from '@/lib/highlight';

export type CodeTab = { id: string; label: string; file?: string; code: string };

export function CodeTabs({ tabs, group = 'code' }: { tabs: CodeTab[]; group?: string }) {
  const [active, setActive] = useState(tabs[0].id);
  const tab = tabs.find((t) => t.id === active)!;
  const clean = tab.code.replaceAll('«hl»', '');
  return (
    <div className="code">
      <div className="code-bar">
        <div className="tabs" role="tablist" aria-label="Language">
          {tabs.map((t) => (
            <button
              key={t.id}
              role="tab"
              type="button"
              className="tab"
              aria-selected={t.id === active}
              onClick={() => setActive(t.id)}
            >
              {t.id === active && <motion.span layoutId={`${group}-tab`} className="tbg" transition={{ type: 'spring', duration: 0.35, bounce: 0.1 }} />}
              <span>{t.label}</span>
            </button>
          ))}
        </div>
        {tab.file && <span className="file">{tab.file}</span>}
        <CopyButton text={clean} label={`Copy ${tab.label} code`} />
      </div>
      <AnimatePresence mode="wait" initial={false}>
        <motion.pre
          key={tab.id}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
        >
          <code>{highlight(tab.code)}</code>
        </motion.pre>
      </AnimatePresence>
    </div>
  );
}
