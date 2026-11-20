#!/usr/bin/env python3
"""Build data/wc26.sqlite from data/ + raw/. Re-runnable and rollback-safe.

Safety model:
  1. Validate ALL inputs before building anything (missing files, row counts,
     required columns, parseable JSON). Failure: BUILD REFUSED, existing DB
     untouched.
  2. Build into a temporary database next to the target.
  3. Validate the built database (counts, uniqueness, cross-check consistency).
     Any failure: temp file deleted, existing DB untouched.
  4. Only then os.replace() the temp file over data/wc26.sqlite (atomic on the
     same filesystem). A crash at any earlier point leaves the old DB intact.

Run from anywhere: paths are resolved relative to this script.
"""
import csv, json, sqlite3, glob, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILT_AT = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')

REQUIRED = ['data/matches.csv', 'data/fifa_crosscheck.csv', 'data/ingest_notes.csv',
            'data/stadium_coords.json', 'data/stadium_axes.json',
            'data/source_manifest.json', 'db/schema.sql']
WIKITEXT = ['raw/wikitext/group_%s.json' % c for c in 'ABCDEFGHIJKL'] + \
           ['raw/wikitext/knockout.json', 'raw/wikitext/r32.json', 'raw/wikitext/final.json']

def fail(msg):
    sys.exit('BUILD REFUSED: ' + msg)

missing = [f for f in REQUIRED + WIKITEXT if not os.path.isfile(os.path.join(ROOT, f))]
weather_files = sorted(glob.glob(os.path.join(ROOT, 'raw', 'weather_*.json')))
if len(weather_files) != 16:
    missing.append('raw/weather_*.json (need 16 stadium files, found %d; run scripts/fetch_weather.py)' % len(weather_files))
if missing:
    fail('missing inputs: ' + ', '.join(missing))

ROOF = {
 'AT&T Stadium': ('climate_controlled', 'reported closed throughout the tournament (Stadia Magazine, 2026-06-11); not per-match evidence'),
 'Mercedes-Benz Stadium': ('climate_controlled', 'reported closed for all its games (Stadia Magazine, 2026-06-11); not per-match evidence'),
 'NRG Stadium': ('climate_controlled', 'reported operating with closed roof and AC (BBC stadium guide, 2026); not per-match evidence'),
 'SoFi Stadium': ('canopy_open_sides', 'fixed translucent canopy, sides open; passively cooled (Stadia Magazine, 2026-06-11)'),
 'BC Place': ('retractable_no_ac', 'expected open for World Cup matches (BBC stadium guide, 2026); per-match state unresolved'),
}
WEATHER_SOURCE = 'open-meteo archive API, default best-match model (exact model and grid resolution not verified for these locations)'

def load_inputs():
    p = lambda f: os.path.join(ROOT, f)
    manifest = json.load(open(p('data/source_manifest.json')))
    coords = {t: (la, lo) for t, la, lo in json.load(open(p('data/stadium_coords.json'))) if la}
    coords['NRG Stadium'] = (29.68472222, -95.41083333)
    axes = json.load(open(p('data/stadium_axes.json')))
    matches = list(csv.DictReader(open(p('data/matches.csv'))))
    need_cols = {'stage','date','kickoff_local','utc_offset','team1','team2','score1','score2',
                 'aet','penalties','fh_goals1','fh_goals2','goals1_minutes','goals2_minutes','stadium','fifa_url'}
    if not matches or not need_cols.issubset(matches[0].keys()):
        fail('matches.csv missing required columns: %s' % sorted(need_cols - set(matches[0].keys() if matches else [])))
    if len(matches) != 104:
        fail('matches.csv has %d rows, expected 104' % len(matches))
    xcheck = list(csv.DictReader(open(p('data/fifa_crosscheck.csv'))))
    if len(xcheck) != 104 or not {'match_id','result'}.issubset(xcheck[0].keys()):
        fail('fifa_crosscheck.csv must have 104 rows with match_id,result; found %d rows' % len(xcheck))
    xmap = {int(r['match_id']): r['result'] for r in xcheck}
    if sorted(xmap) != list(range(1, 105)):
        fail('fifa_crosscheck.csv match_ids must be exactly 1..104')
    notes = list(csv.DictReader(open(p('data/ingest_notes.csv'))))
    for wf in WIKITEXT:
        d = json.load(open(p(wf)))  # provenance input: must at least parse
        if not isinstance(d, dict):
            fail('%s is not a JSON object' % wf)
    return manifest, coords, axes, matches, xmap, notes

def build(tmp, manifest, coords, axes, matches, xmap, notes):
    p = lambda f: os.path.join(ROOT, f)
    db = sqlite3.connect(tmp)
    db.executescript(open(p('db/schema.sql')).read())
    cities = {}
    for r in matches:
        cities.setdefault(r['stadium'], r['city'])
    weather_rows = []
    for f in weather_files:
        d = json.load(open(f))
        if 'hourly' not in d:
            fail('%s is not a valid Open-Meteo archive response' % f)
        safe = os.path.basename(f)[8:-5].replace('_', ' ')
        name = safe.replace('ATT', 'AT&T').replace('Levis', "Levi's")
        off = d.get('utc_offset_seconds')
        tz = d.get('timezone')
        h = d['hourly']
        ret = manifest.get('raw/' + os.path.basename(f), {}).get('retrieved_at')
        for i, ts in enumerate(h['time']):
            loc = datetime.datetime.strptime(ts, '%Y-%m-%dT%H:%M')
            ts_utc = ((loc - datetime.timedelta(seconds=off)).replace(tzinfo=datetime.timezone.utc)
                      .isoformat(timespec='seconds').replace('+00:00', 'Z')) if off is not None else None
            weather_rows.append((name, ts, ts_utc, tz, h['wind_speed_10m'][i], h['wind_direction_10m'][i],
                                 h['temperature_2m'][i], h['relative_humidity_2m'][i], h['precipitation'][i],
                                 WEATHER_SOURCE, ret))
    with db:  # one transaction inside the temp file
        for name in sorted(coords):
            la, lo = coords[name]
            rc, rr = ROOF.get(name, ('open_air', ''))
            db.execute('INSERT INTO stadiums(name,city,lat,lon,roof_class,roof_reported,stadium_axis_deg,retrieved_at) VALUES(?,?,?,?,?,?,?,?)',
                       (name, cities.get(name, ''), la, lo, rc, rr, axes.get(name), BUILT_AT))
        for i, r in enumerate(matches, start=1):
            db.execute('''INSERT INTO matches(match_id,stage,date_local,kickoff_local,utc_offset,team1,team2,score1,score2,aet,penalties,
                          fh_goals1,fh_goals2,goals1_minutes,goals2_minutes,stadium_name,fifa_url,provisional,retrieved_at)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                       (i, r['stage'], r['date'], r['kickoff_local'], int(r['utc_offset']), r['team1'], r['team2'],
                        int(r['score1']), int(r['score2']), int(r['aet']), r['penalties'] or None,
                        int(r['fh_goals1']), int(r['fh_goals2']), r['goals1_minutes'], r['goals2_minutes'],
                        r['stadium'], r['fifa_url'],
                        0 if xmap.get(i) == 'score_match' else 1,
                        manifest.get('raw/wikitext', {}).get('retrieved_at')))
        for mid, t1, t2 in db.execute('SELECT match_id, team1, team2 FROM matches').fetchall():
            for team in (t1, t2):
                for half in (1, 2):
                    db.execute('INSERT INTO team_halves(match_id,team,half) VALUES(?,?,?)', (mid, team, half))
        db.executemany('INSERT OR REPLACE INTO weather_hourly(stadium_name,ts_local,ts_utc,tz_iana,wind_speed_kmh,wind_dir_deg,temperature_c,rel_humidity,precip_mm,source,retrieved_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                       weather_rows)
        for n in notes:
            db.execute('INSERT INTO ingest_log(source,detail,retrieved_at) VALUES(?,?,?)',
                       (n['source'], n['detail'], n['retrieved_at']))
        db.execute('INSERT INTO ingest_log VALUES(NULL,?,?,?)', ('build_db', 'rebuild at ' + BUILT_AT, BUILT_AT))
    return db

def validate(db):
    errs = []
    def q(s): return db.execute(s).fetchone()[0]
    if q('SELECT COUNT(*) FROM stadiums') != 16: errs.append('stadiums count')
    if q('SELECT COUNT(*) FROM matches') != 104: errs.append('matches count')
    if q('SELECT COUNT(*) FROM team_halves') != 416: errs.append('team_halves count')
    if q('SELECT COUNT(*) FROM weather_hourly') != 15744: errs.append('weather count')
    if q('SELECT COUNT(*) FROM matches WHERE provisional=0') != 98: errs.append('provisional=0 count (expected 98 from data/fifa_crosscheck.csv)')
    if q('SELECT COUNT(*) FROM matches WHERE fifa_url IS NULL OR fifa_url=""'): errs.append('matches missing fifa_url')
    if q('SELECT COUNT(*) FROM (SELECT match_id FROM team_halves GROUP BY match_id HAVING COUNT(*)<>4)'): errs.append('halves per match')
    if q('SELECT COUNT(*) FROM weather_hourly WHERE ts_utc IS NULL OR tz_iana IS NULL'): errs.append('weather missing ts_utc/tz')
    return errs

def main():
    manifest, coords, axes, matches, xmap, notes = load_inputs()
    target = os.path.join(ROOT, 'data', 'wc26.sqlite')
    tmp = os.path.join(ROOT, 'data', '.wc26.build.%d.sqlite' % os.getpid())
    try:
        db = build(tmp, manifest, coords, axes, matches, xmap, notes)
        errs = validate(db)
        db.close()
        if errs:
            os.remove(tmp)
            fail('built database failed validation: ' + ', '.join(errs) + ' (existing DB untouched)')
        os.replace(tmp, target)  # atomic on the same filesystem
    except SystemExit:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    except Exception as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        fail('unexpected error (%s); existing DB untouched' % e)
    print('built %s (atomic replace)' % target)
    for t in ('stadiums', 'matches', 'team_halves', 'weather_hourly'):
        print(t + ':', sqlite3.connect(target).execute('SELECT COUNT(*) FROM ' + t).fetchone()[0])

if __name__ == '__main__':
    main()
