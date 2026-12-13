import { ImageResponse } from 'next/og';

export const OG_SIZE = { width: 1200, height: 630 };

/** Space Grotesk Bold as TTF for Satori; falls back to the default font if the fetch fails. */
async function displayFont(): Promise<ArrayBuffer | null> {
  try {
    const css = await (await fetch('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@700')).text();
    const url = css.match(/src: url\((.+?)\) format\('(?:opentype|truetype)'\)/)?.[1];
    return url ? await (await fetch(url)).arrayBuffer() : null;
  } catch {
    return null;
  }
}

function MarkSvg({ size, ring = '#07080B', route = '#1766C4' }: { size: number; ring?: string; route?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 120 120">
      <g fill="none" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round">
        <path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke={ring} />
        <path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke={ring} />
        <path d="M10 80 H36 L62 42 H110" stroke={route} />
      </g>
    </svg>
  );
}

export async function renderOg() {
  const font = await displayFont();
  return new ImageResponse(
    (
      <div style={{ width: '100%', height: '100%', display: 'flex', background: '#ffffff', fontFamily: font ? 'Display' : 'sans-serif', position: 'relative' }}>
        <div style={{ position: 'absolute', right: -170, top: -120, width: 780, height: 780, borderRadius: 780, background: '#F1F4F7', display: 'flex' }} />
        <div style={{ position: 'absolute', right: -60, top: -10, width: 560, height: 560, borderRadius: 560, background: '#E9F3FF', display: 'flex' }} />
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', padding: '64px 72px', width: '100%' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <MarkSvg size={56} />
            <div style={{ display: 'flex', fontSize: 40, fontWeight: 700, letterSpacing: -2, color: '#07080B' }}>
              sprint<span style={{ color: '#1766C4' }}>zero</span>
            </div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', maxWidth: 680 }}>
            <div style={{ fontSize: 72, fontWeight: 700, letterSpacing: -3.5, lineHeight: 1.02, color: '#07080B' }}>Most requests are easy.</div>
            <div style={{ fontSize: 72, fontWeight: 700, letterSpacing: -3.5, lineHeight: 1.02, color: '#59616C', marginTop: 8 }}>Stop paying frontier prices.</div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, fontSize: 24, color: '#2B313A' }}>
            <div style={{ display: 'flex', padding: '10px 20px', borderRadius: 999, background: '#F1F4F7', border: '1px solid #DDE3EA' }}>
              <span style={{ color: '#1766C4', marginRight: 12 }}>$</span>pip install sprintzero
            </div>
            <span>Open-source LLM router · MIT</span>
          </div>
        </div>
        <div style={{ position: 'absolute', right: 50, top: 130, display: 'flex' }}>
          <MarkSvg size={360} />
        </div>
      </div>
    ),
    { ...OG_SIZE, fonts: font ? [{ name: 'Display', data: font, weight: 700, style: 'normal' }] : undefined }
  );
}
