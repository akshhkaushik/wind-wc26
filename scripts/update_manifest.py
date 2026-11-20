#!/usr/bin/env python3
"""Regenerate data/source_manifest.json with sha256 for every input file.

retrieved_at = when the file's bytes were fetched from the upstream source
  (observed; where only a batch-level time exists, that is stated).
packaged_at  = when this manifest was written. Never conflate the two.
"""
import hashlib, json, os, glob, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGED = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')

# Observed during this project (see raw/README.md and README Provenance):
WEATHER_BATCH = '2026-11-20T04:00:13+00:00'   # single fetch run end; per-file times within the run not individually recorded
WIKITEXT_WINDOW = '2026-11-20T03:47:00+00:00/2026-11-20T03:50:00+00:00'  # per-file mtimes of the original fetch
COORDS_FETCHED = '2026-11-20T03:45:00+00:00'  # Wikipedia API geocoding batch (approximate, batch-level)
AXES_FETCHED = '2026-11-20T03:52:00+00:00'    # OSM Overpass batch (approximate, batch-level)

def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def weather_url(lat, lon):
    return ('https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s'
            '&start_date=2026-06-10&end_date=2026-07-20'
            '&hourly=wind_speed_10m,wind_direction_10m,temperature_2m,relative_humidity_2m,precipitation'
            '&timezone=auto&wind_speed_unit=kmh' % (lat, lon))

def main():
    coords = {t: (la, lo) for t, la, lo in json.load(open(os.path.join(ROOT, 'data/stadium_coords.json'))) if la}
    coords['NRG Stadium'] = (29.68472222, -95.41083333)
    m = {'_about': {
        'packaged_at': PACKAGED,
        'retrieved_at_definition': 'when bytes were fetched from the upstream source; batch-level where per-file times were not recorded',
    }}
    for f in sorted(glob.glob(os.path.join(ROOT, 'raw', 'weather_*.json'))):
        safe = os.path.basename(f)[8:-5].replace('_', ' ')
        name = safe.replace('ATT', 'AT&T').replace('Levis', "Levi's")
        la, lo = coords[name]
        m['raw/' + os.path.basename(f)] = {
            'sha256': sha(f),
            'retrieved_at': WEATHER_BATCH,
            'retrieval_note': 'all 16 files fetched in one scripted run; per-file times within the run not individually recorded',
            'source_url': weather_url(la, lo),
        }
    wt = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'raw', 'wikitext', '*.json'))):
        wt[os.path.basename(f)] = sha(f)
    m['raw/wikitext'] = {
        'files': wt,
        'retrieved_at': WIKITEXT_WINDOW,
        'retrieval_note': 'window from per-file mtimes of the original fetch; exact per-file seconds not recorded',
        'source_url': 'https://en.wikipedia.org/w/api.php (action=parse, prop=wikitext; 2026 FIFA World Cup group A-L, round-of-32, knockout-stage and final articles)',
    }
    m['data/stadium_coords.json'] = {'sha256': sha(os.path.join(ROOT, 'data/stadium_coords.json')),
                                     'retrieved_at': COORDS_FETCHED, 'retrieval_note': 'batch-level time',
                                     'source_url': 'https://en.wikipedia.org/w/api.php (geocoding per stadium article)'}
    m['data/stadium_axes.json'] = {'sha256': sha(os.path.join(ROOT, 'data/stadium_axes.json')),
                                   'retrieved_at': AXES_FETCHED, 'retrieval_note': 'batch-level time',
                                   'source_url': 'https://overpass-api.de/api/interpreter (stadium polygons; building long axis via PCA, NOT verified pitch axis)'}
    for f in ('data/matches.csv', 'data/fifa_crosscheck.csv', 'data/ingest_notes.csv', 'data/ends_coding_sheet.csv'):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p):
            m[f] = {'sha256': sha(p), 'packaged_at': PACKAGED,
                    'note': 'derived/authored in-repo; see README Provenance'}
    out = os.path.join(ROOT, 'data', 'source_manifest.json')
    json.dump(m, open(out, 'w'), indent=1, sort_keys=True)
    print('wrote', out, '(%d entries)' % len(m))

if __name__ == '__main__':
    main()
