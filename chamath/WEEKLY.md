# Weekly issue

One new issue a week, never two within six days. The source is the newsletter email, whose plain text ends with the public article address. Only `issues.js` changes; `index.html` renders it, and the newest issue becomes the lead.

1. Pick the strongest newsletter from the last seven days that isn't in `issues` yet. Prefer a single-subject piece over a round-up.
2. Put a new object at the front of `issues`:
   `id`, `date` ("26 Dec 2026"), `by`, `title` (exact), `short` (cover title, optional), `dek`, `brief`, `chart`, `url`, `access`, `c`, `on`, `mark`, `svg`.
3. `brief` is our own summary in 3 to 5 plain paragraphs. Never paste the newsletter's text, images or paid sections. Every number must be in the source, and claims stay attributed.
4. `chart` is optional: `{title, rows: [[label, value, start %, width %]], note}`. Bars start at zero and are drawn to scale. Leave it out if the source has no real comparison. For two charts, use `charts: [...]` instead.
   Optional flags: `dive: true` puts the issue in Deep dives (for Chamath's deep dives), and `archive: true` moves it to the collapsed Archive. A new weekly issue goes first and leads the page whatever its flags.
5. `svg` is the cover: shapes only, 400 x 500, first element `<rect width="400" height="500" fill="...">`. Keep the top 170 units clear for the title. One object from the subject, flat colour, light from the left. Pick a ground colour the last three covers don't use.
6. Every article is read on this site. Don't add lists that only link elsewhere. The page adds one small source link from `url`; if the email has no web version, use https://research.socialcapital.com.
7. Set `access` after reading the email to its end: `summary` (we read the whole article) or `intro` (it stops at "Become a Member To Read The Full Deep Dive" or similar; say so in the first line of `brief`).
8. Links must be the public article address, with no tracking or login parameters.
9. Run `node chamath/tools/check.mjs`, then look at the page at phone and desktop width before publishing.

If there is no new newsletter, publish nothing.
