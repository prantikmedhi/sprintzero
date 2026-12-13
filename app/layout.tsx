import type { Metadata, Viewport } from 'next';
import { Space_Grotesk, Inter_Tight, IBM_Plex_Mono } from 'next/font/google';
import './globals.css';
import { Header } from '@/components/Header';
import { Footer } from '@/components/Footer';
import { ScrollFX } from '@/components/ScrollFX';

const display = Space_Grotesk({ subsets: ['latin'], weight: ['500', '700'], variable: '--f-display', display: 'swap' });
const body = Inter_Tight({ subsets: ['latin'], weight: ['400', '500', '600'], variable: '--f-body', display: 'swap' });
const mono = IBM_Plex_Mono({ subsets: ['latin'], weight: ['400', '500'], variable: '--f-mono', display: 'swap' });

export const metadata: Metadata = {
  title: { default: 'SprintZero — the open-source LLM router', template: '%s · SprintZero' },
  description:
    'SprintZero sits in front of your models and sends each request to the cheapest one that can actually answer it. Your app changes one line — the base URL.',
  icons: { icon: '/icon.svg' },
};

export const viewport: Viewport = { themeColor: '#ffffff', colorScheme: 'light', width: 'device-width', initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body>
        <Header />
        <main id="main">{children}</main>
        <Footer />
        <ScrollFX />
      </body>
    </html>
  );
}
