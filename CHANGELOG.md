# Changelog

## v7 — 2026-12-05
- HTML: filter buttons (all / following / unfollowed / excluded), search, multi-select, batch export of `exclude.txt` and `urls.txt`.
- `--exclude PATH`: an `exclude.txt` file is authoritative; excluded accounts are skipped in txt/part but kept in json.
- `--prune`: drop unfollowed accounts from txt/part (json keeps them).
- json fields: `active`, `first_seen`, `last_seen`, `excluded`.
- Progress lines: `page 12/249 … +0 new, +1 this run, store N`, smoothed ETA; DONE summary with refreshed/unfollowed counts.

## v6 — 2026-12-05
- Unfollowed accounts are kept by default and flagged `active: false` (only a complete sweep decides).

## v5 — 2026-12-04
- Interactive avatar wall (embedded JSON, sort buttons, search).
- Follower counts on every card, sorted high to low; `--sort followers|name|none`.
- Follower stats refreshed for already-known accounts on every run.
- Empty-response detection (`possible rate limit`), longer backoff, checkpoint every 20 pages.

## v4 — 2026-12-04
- Parallel page fetching (`--concurrency`, default 5): 4,961 accounts in ~42 s.

## v3 — 2026-12-04
- Python tool packaged as a standalone repo (signing via py-mini-racer), `--split` chunked output.
