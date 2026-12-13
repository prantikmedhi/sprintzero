import { ImageResponse } from 'next/og';

export const dynamic = 'force-static';
export const size = { width: 180, height: 180 };
export const contentType = 'image/png';

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#07080B' }}>
        <svg width={124} height={124} viewBox="0 0 120 120">
          <g fill="none" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round">
            <path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke="#F1F4F7" />
            <path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke="#F1F4F7" />
            <path d="M10 80 H36 L62 42 H110" stroke="#6FB5FC" />
          </g>
        </svg>
      </div>
    ),
    size
  );
}
