# Raw upstream snapshots

`weather_*.json` — Open-Meteo archive API responses, one per stadium, fetched in
a single scripted run ending 2026-11-20T04:00:13Z (per-file times within the run
not individually recorded). Exact request URL per file is in
`data/source_manifest.json`. Refetch with `python3 scripts/fetch_weather.py`.

`wikitext/*.json` — Wikipedia action API responses (action=parse, prop=wikitext)
for the 2026 FIFA World Cup group A-L, round-of-32, knockout-stage and final
articles, fetched 2026-11-20 between ~03:47 and ~03:50 UTC (window from file
mtimes of the original fetch). These are the reproducible input for the matches
layer: `python3 scripts/parse_wikipedia.py` regenerates `data/matches.csv` from
them byte-identically. Respect Wikimedia rate limits and set a User-Agent when
refetching.
