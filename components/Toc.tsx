'use client';
import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';

export function Toc({ items }: { items: { id: string; label: string }[] }) {
  const [active, setActive] = useState(items[0].id);
  useEffect(() => {
    const els = items.map((i) => document.getElementById(i.id)).filter(Boolean) as HTMLElement[];
    const io = new IntersectionObserver(
      (entries) => {
        const vis = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (vis[0]) setActive(vis[0].target.id);
      },
      { rootMargin: '-20% 0px -60% 0px' }
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [items]);
  return (
    <nav className="toc" aria-label="On this page">
      <b>On this page</b>
      <div style={{ position: 'relative' }}>
        <span className="toc-line" style={{ top: 0 }} />
        {items.map((i) => (
          <a key={i.id} href={`#${i.id}`} data-active={i.id === active}>
            {i.id === active && <motion.span layoutId="toc-rail" className="rail" transition={{ type: 'spring', duration: 0.4, bounce: 0.15 }} />}
            {i.label}
          </a>
        ))}
      </div>
    </nav>
  );
}
