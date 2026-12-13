'use client';
import dynamic from 'next/dynamic';

export const HeroScene = dynamic(() => import('./HeroScene'), {
  ssr: false,
  loading: () => <div className="hero-canvas" aria-hidden />,
});
