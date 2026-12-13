'use client';
import { usePathname } from 'next/navigation';
import { useEffect } from 'react';
import { gsap, ScrollTrigger } from '@/lib/gsap';

/**
 * Site-wide scroll choreography. Any element with data-reveal fades up as it enters;
 * data-reveal="stagger" staggers its direct children; data-parallax="n" drifts by n%.
 */
export function ScrollFX() {
  const path = usePathname();
  useEffect(() => {
    const mm = gsap.matchMedia();
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      const singles = gsap.utils.toArray<HTMLElement>('[data-reveal]:not([data-reveal="stagger"])');
      gsap.set(singles, { autoAlpha: 0, y: 28 });
      ScrollTrigger.batch(singles, {
        start: 'top 92%',
        once: true,
        onEnter: (els) => gsap.to(els, { autoAlpha: 1, y: 0, duration: 0.9, ease: 'expo.out', stagger: 0.08, overwrite: true }),
      });

      gsap.utils.toArray<HTMLElement>('[data-reveal="stagger"]').forEach((group) => {
        const kids = Array.from(group.children) as HTMLElement[];
        gsap.from(kids, {
          autoAlpha: 0,
          y: 24,
          duration: 0.8,
          ease: 'expo.out',
          stagger: 0.06,
          scrollTrigger: { trigger: group, start: 'top 88%', once: true },
        });
      });

      gsap.utils.toArray<HTMLElement>('[data-parallax]').forEach((el) => {
        const amt = parseFloat(el.dataset.parallax || '10');
        gsap.fromTo(el, { yPercent: -amt / 2 }, {
          yPercent: amt / 2,
          ease: 'none',
          scrollTrigger: { trigger: el.parentElement || el, start: 'top bottom', end: 'bottom top', scrub: true },
        });
      });
    });
    const t = window.setTimeout(() => ScrollTrigger.refresh(), 120);
    document.fonts?.ready.then(() => ScrollTrigger.refresh());
    return () => { window.clearTimeout(t); mm.revert(); };
  }, [path]);
  return null;
}
