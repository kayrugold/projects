import fs from 'node:fs';
import path from 'node:path';

const SITE = 'https://andysdevstudio.pages.dev';
const PUBLIC_DIR = path.resolve(process.cwd(), 'public');
const EXCLUDED_FILES = new Set([
  '404.html',
  'googled8e39361f73349d6.html',
  'privacy-policy.html',
  'return-policy.html',
  'shipping-policy.html',
]);

function walk(dir, rel = '') {
  const urls = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const entryRel = rel ? `${rel}/${entry.name}` : entry.name;
    if (entry.isDirectory()) {
      if (entryRel === 'pfg' || entryRel.startsWith('pfg/') || entryRel === 'assets' || entryRel === 'data' || entryRel === 'merch') {
        continue;
      }
      urls.push(...walk(path.join(dir, entry.name), entryRel));
    } else if (entry.name.endsWith('.html')) {
      if (EXCLUDED_FILES.has(entryRel)) continue;
      if (entry.name === 'index.html') {
        urls.push(rel ? `/${rel}/` : '/');
      } else {
        urls.push(`/${entryRel}`);
      }
    }
  }
  return urls;
}

const discovered = Array.from(new Set(['/', '/trucking-shirts/', ...walk(PUBLIC_DIR)])).sort((a, b) => {
  if (a === '/') return -1;
  if (b === '/') return 1;
  if (a === '/trucking-shirts/') return -1;
  if (b === '/trucking-shirts/') return 1;
  return a.localeCompare(b);
});

const xml = [
  '<?xml version="1.0" encoding="UTF-8"?>',
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
  ...discovered.map((route) => `  <url><loc>${SITE}${route}</loc></url>`),
  '</urlset>',
  '',
].join('\n');

fs.writeFileSync(path.join(PUBLIC_DIR, 'sitemap.xml'), xml, 'utf8');
console.log(`Generated public/sitemap.xml with ${discovered.length} public URLs.`);
