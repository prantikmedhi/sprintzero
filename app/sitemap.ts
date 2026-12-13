import type { MetadataRoute } from 'next';
import { PAGES, SITE } from '@/lib/site';

export const dynamic = 'force-static';

export default function sitemap(): MetadataRoute.Sitemap {
  const lastModified = new Date();
  return PAGES.map((p) => ({
    url: `${SITE.url}${p.path}`,
    lastModified,
    changeFrequency: p.path === '/' ? 'weekly' : 'monthly',
    priority: p.priority,
  }));
}
