# wind-wc26

Does wind affect how football is played? A dataset and analysis pipeline for the
FIFA World Cup 2026 (men's, USA/Canada/Mexico, 11 June - 19 July 2026).

The question is about **process statistics**, not match results: do things like
long-pass completion, crossing, goalkeeping distribution and shot selection change
when a team attacks with, against or across the wind?

## Requirements

Python 3.9+ (standard library only). `curl` and internet access are needed only to
re-fetch raw data; the committed raw files let you rebuild offline.

## Quick start

```
cd wind-wc26
python3 scripts/build_db.py      # builds data/wc26.sqlite from committed inputs
python3 scripts/smoke_test.py    # offline checks: row counts, joins, coverage
python3 -m unittest discover -s tests   # rollback-safety and durability tests
```

`build_db.py` validates every input first, builds into a temporary database,
validates the result, and only then atomically replaces `data/wc26.sqlite`. Any
failure leaves the existing database untouched (the tests prove this). To re-fetch
raw weather: `python3 scripts/fetch_weather.py` (Open-Meteo archive). The matches
layer is derived from the committed Wikipedia wikitext snapshots in
`raw/wikitext/` by `python3 scripts/parse_wikipedia.py` (regenerates
`data/matches.csv` byte-identically). `scripts/update_manifest.py` refreshes
checksums in `data/source_manifest.json`.

## What is in the database today

| Layer | Rows | Status |
| --- | --- | --- |
| `matches` | 104 | Full schedule + results + scorer minutes, parsed from the committed Wikipedia wikitext snapshots. All 104 rows cross-checked against their FIFA match-centre pages: **98 scores identical** (`provisional=0`), 0 mismatches; 6 pages (match_ids 5, 11, 14, 53, 58, 104) rendered no score for the fetcher and remain `provisional=1`. Evidence: `data/fifa_crosscheck.csv` (durable input, re-imported on every build). `provisional=0` means only score1/score2 matched FIFA; kickoffs, scorers and half splits are NOT externally verified. The final's match-centre page rendered "TBD vs TBD" for the fetcher although the match was played (its official PMSR PDF exists); re-resolution may need a different render path. |
| `stadiums` | 16 | Coordinates (Wikipedia API). `roof_class` is venue capability; `roof_reported` is attributed reporting, not per-match evidence. |
| `team_halves` | 416 | One row per team per regulation half. `attack_end_deg` empty until coded from video. Extra time not modelled; if added it must be separate period records, never merged into halves. |
| `weather_hourly` | 15,744 | Hourly wind speed/direction, temperature, humidity, precipitation per stadium, 10 Jun - 20 Jul, Open-Meteo archive. Stored as local time + derived UTC + IANA timezone. Model note: archive default ("best match") model; the exact model and grid resolution for these locations are not verified. Either way it is open-field model data, not an in-stadium measurement. |
| `data/ends_coding_sheet.csv` | 416 | Work sheet for coding attacking ends from video. |

First-half goal splits derive from listed scorer minutes (126 of 308 goals in
minutes 0-45+). Listed minutes summing to the reported score for all 104 matches
is an internal consistency check, not external validation.

## Blocking gaps for the core question

These are not nice-to-haves; the wind-vs-play question cannot be answered until
they are resolved.

1. **Per-half process stats.** Audited FIFA's post-match summary reports (PMSR)
   for 5 matches across group, knockout and the final (M01, M12, M51, M83, M104)
   plus the full-time report for M01. The template is identical (~52 pages):
   team totals only - passes, completion %, crosses, phase-of-play long-ball
   share, goalkeeping distribution by type, direction and complete/incomplete.
   No half splits, no long-pass completion, no distribution distances in any of
   them. A structured dataset of the same PMSR content exists on Kaggle
   (worldcup-2026-open-data, ~95,739 rows; its page shows both "CC0" and a
   "CC BY 4.0" badge - licence ambiguity unresolved), so its coverage ceiling is
   the same. Other FIFA documents or sources may still carry per-half detail;
   we have not found one. Wind direction changes meaning at half time, so
   match-level stats cannot answer the question alone.
2. **Attacking end per half.** We have not found a structured source; coding
   from video is the expected route, but its coverage is unproven - some footage
   may not show end choice at all. Record `end_confidence` honestly.
3. **Pitch axis per stadium.** `stadium_axis_deg` is a building long-axis
   estimate (OSM stadium polygon, principal component), not a verified pitch
   axis. Do not compute wind-relative exposure until pitch axis and end
   alignment are verified per stadium.
4. **Per-match roof state.** Dallas, Atlanta and Houston are reported to have
   played with closed roofs and AC (attributed in `roof_reported`); BC Place was
   expected open. Per-match evidence not collected, and a closed roof is not
   evidence of zero air movement at pitch level - roof status is an exposure
   stratum with unknown within-stratum exposure, not a wind-exposure zero.

## Provenance

Every input file carries a sha256 in `data/source_manifest.json`, regenerated by
`scripts/update_manifest.py`. `retrieved_at` is when bytes were fetched from the
upstream source (batch-level where per-file times were not recorded, stated per
entry); `packaged_at` is when the manifest was written. The two are never mixed.
Upstream snapshots are committed: Open-Meteo responses in `raw/`, Wikipedia
wikitext in `raw/wikitext/`. The FIFA cross-check evidence is
`data/fifa_crosscheck.csv`; build-time audit notes are `data/ingest_notes.csv`.

## Sources and licences

- Wikipedia match boxes (schedule, scores, scorers, venues, kickoffs): CC BY-SA 4.0.
- Open-Meteo Historical Weather API: free for non-commercial use, CC BY 4.0,
  credit Open-Meteo.com. Raw responses committed under `raw/`.
- OpenStreetMap stadium polygons: ODbL.
- FIFA match centre / PDF reports: FIFA copyright; used for cross-checking.

## Next steps, in dependency order

1. Re-resolve the 6 FIFA match-centre pages that rendered no score
   (match_ids 5, 11, 14, 53, 58, 104); the final's PMSR PDF exists, so its
   page may only need a different render path.
2. Verify pitch axis per stadium from satellite imagery.
3. Code attacking ends from video into `ends_coding_sheet.csv`, then load.
4. Audit the remaining FIFA per-match document types (beyond the PMSR/full-time
   template already checked on 5 matches) for per-half process stats;
   if none exist, decide on manual coding or an alternative source.
5. Only then compute wind-relative-to-attack exposure per team-half.

See `docs/ANALYSIS_PLAN.md` for the metric list and statistics plan.
