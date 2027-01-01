import { defineConfig } from 'astro/config';

// GitHub supplies the complete Pages URL, including a project repository's subpath.
const published = new URL(process.env.PAGES_BASE_URL || 'https://www.busyram.com/');

export default defineConfig({
  site: published.origin,
  base: published.pathname,
  output: 'static',
  trailingSlash: 'always',
  devToolbar: { enabled: false },
  server: { host: '127.0.0.1', port: 4321 },
  markdown: { shikiConfig: { theme: 'github-light' } },
});
