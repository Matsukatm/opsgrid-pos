# Build
1. Install Node 20 or newer.
2. `cp .env.example .env`
3. `npm install`
4. `npm run dev` (proxies /api to localhost:8000) or `npm run build`; output is in `dist/`.

Serve over HTTPS with all unknown paths falling back to index.html. Change the cache name in public/sw.js to drop old caches.
PWA: some browsers require 192px and 512px PNG icons for install; add them to the manifest.
