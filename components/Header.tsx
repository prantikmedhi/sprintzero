'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import { AnimatePresence, motion, useMotionValueEvent, useScroll } from 'framer-motion';
import { Wordmark } from './Logo';
import { Github, Arrow } from './Icons';
import { NAV, GITHUB } from '@/lib/nav';

const ease = [0.23, 1, 0.32, 1] as const;

export function Header() {
  const path = usePathname();
  const { scrollY } = useScroll();
  const [scrolled, setScrolled] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  useMotionValueEvent(scrollY, 'change', (y) => {
    const prev = scrollY.getPrevious() ?? 0;
    setScrolled(y > 12);
    setHidden(y > 320 && y > prev + 2 && !open);
    if (y < prev - 2) setHidden(false);
  });

  useEffect(() => setOpen(false), [path]);
  useEffect(() => {
    document.documentElement.style.overflow = open ? 'hidden' : '';
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  const isActive = (href: string) => path === href || path === href.replace(/\/$/, '');

  return (
    <>
      <motion.header
        className="hdr"
        data-scrolled={scrolled || open}
        animate={{ y: hidden ? '-100%' : '0%' }}
        transition={{ duration: 0.32, ease }}
      >
        <div className="hdr-bg" />
        <div className="wrap hdr-inner" style={{ position: 'relative' }}>
          <Link href="/" aria-label="SprintZero home"><Wordmark /></Link>
          <nav className="nav" aria-label="Main" onMouseLeave={() => setHover(null)}>
            {NAV.map((n) => (
              <Link
                key={n.href}
                href={n.href}
                className="nl"
                aria-current={isActive(n.href) ? 'page' : undefined}
                onMouseEnter={() => setHover(n.href)}
                onFocus={() => setHover(n.href)}
              >
                {hover === n.href && (
                  <motion.span layoutId="nav-pill" className="pill" transition={{ type: 'spring', duration: 0.35, bounce: 0.12 }} />
                )}
                <span>{n.label}</span>
                {isActive(n.href) && <motion.i layoutId="nav-dot" className="dot" transition={{ type: 'spring', duration: 0.4, bounce: 0.2 }} />}
              </Link>
            ))}
            <a className="btn btn-ink" href={GITHUB}>
              <Github size={17} /> GitHub
            </a>
          </nav>
          <button className="burger" aria-label="Menu" aria-expanded={open} aria-controls="sheet" onClick={() => setOpen((o) => !o)}>
            <span><i /><i /></span>
          </button>
        </div>
      </motion.header>

      <AnimatePresence>
        {open && (
          <motion.div
            id="sheet"
            className="sheet"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2, ease }}
          >
            {[{ href: '/', label: 'Home' }, ...NAV].map((n, i) => (
              <motion.div
                key={n.href}
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease, delay: 0.04 + i * 0.035 }}
              >
                <Link className="sl" href={n.href} aria-current={isActive(n.href) ? 'page' : undefined}>
                  {n.label} <Arrow size={22} />
                </Link>
              </motion.div>
            ))}
            <a className="btn btn-ink" href={GITHUB}><Github size={17} /> Star on GitHub</a>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
