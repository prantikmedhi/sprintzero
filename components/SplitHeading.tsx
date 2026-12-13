'use client';
import { useRef, type ElementType, type ReactNode } from 'react';
import { gsap, SplitText, useGSAP } from '@/lib/gsap';

type Props = {
  as?: ElementType;
  className?: string;
  children: ReactNode;
  delay?: number;
  /** Animate on mount (hero) instead of on scroll. */
  immediate?: boolean;
  id?: string;
};

/** Headline that rises line by line out of a mask. */
export function SplitHeading({ as: Tag = 'h2', className, children, delay = 0, immediate = false, id }: Props) {
  const ref = useRef<HTMLElement>(null);
  useGSAP(
    () => {
      const el = ref.current;
      if (!el) return;
      const mm = gsap.matchMedia();
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const split = SplitText.create(el, {
          type: 'lines',
          mask: 'lines',
          linesClass: 'split-line-inner',
          autoSplit: true,
          onSplit: (self) =>
            gsap.from(self.lines, {
              yPercent: 105,
              duration: 1.1,
              ease: 'expo.out',
              stagger: 0.09,
              delay,
              scrollTrigger: immediate ? undefined : { trigger: el, start: 'top 88%', once: true },
            }),
        });
        return () => split.revert();
      });
    },
    { scope: ref }
  );
  return (
    <Tag ref={ref} className={className} id={id}>
      {children}
    </Tag>
  );
}
