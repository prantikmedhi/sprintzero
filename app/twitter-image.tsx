import { renderOg, OG_SIZE } from '@/lib/og';

export const dynamic = 'force-static';
export const alt = 'SprintZero — Most requests are easy. Stop paying frontier prices.';
export const size = OG_SIZE;
export const contentType = 'image/png';

export default function TwitterImage() {
  return renderOg();
}
