# Progress sync for the library

Keeps reading progress and bookmarks the same on every device. It stores one blob, encrypted in the
browser with a key derived from the library key, so the worker cannot read it. Without the worker the
library still works and remembers progress on each device separately.

Deploy from a browser:
https://deploy.workers.cloudflare.com/?url=https://github.com/brendanacon/brendanco/tree/main/chamath/library/worker

Or from this folder: `npx wrangler deploy`.

The name must stay `chamath-library`, because `chamath/library/index.html` calls
`https://chamath-library.brendanaconnaughton.workers.dev/`.
If the library key ever changes, `ALLOW` in `wrangler.toml` must change with it: it is the SHA-256 of the
hex id that `unlock()` derives with the info string `sync-id`.
