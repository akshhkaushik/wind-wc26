#!/usr/bin/env python3
"""Offline checks against data/wc26.sqlite. Exits non-zero on any failure."""
import sqlite3, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = sqlite3.connect(os.path.join(ROOT, 'data', 'wc26.sqlite'))
fails = []
def check(name, got, want):
    ok = got == want
    print(('PASS' if ok else 'FAIL'), name, got)
    if not ok: fails.append(name)
check('stadiums', db.execute('SELECT COUNT(*) FROM stadiums').fetchone()[0], 16)
check('matches', db.execute('SELECT COUNT(*) FROM matches').fetchone()[0], 104)
check('team_halves', db.execute('SELECT COUNT(*) FROM team_halves').fetchone()[0], 416)
check('weather rows', db.execute('SELECT COUNT(*) FROM weather_hourly').fetchone()[0], 15744)
check('matches missing kickoff-day weather', db.execute("""SELECT COUNT(*) FROM matches m WHERE NOT EXISTS
  (SELECT 1 FROM weather_hourly w WHERE w.stadium_name=m.stadium_name AND substr(w.ts_local,1,10)=m.date_local)""").fetchone()[0], 0)
check('weather rows with ts_utc + tz', db.execute('SELECT COUNT(*) FROM weather_hourly WHERE ts_utc IS NOT NULL AND tz_iana IS NOT NULL').fetchone()[0], 15744)
check('matches with fifa_url', db.execute("SELECT COUNT(*) FROM matches WHERE fifa_url LIKE 'http%'").fetchone()[0], 104)
check('halves per match', db.execute('SELECT COUNT(DISTINCT match_id) FROM (SELECT match_id FROM team_halves GROUP BY match_id HAVING COUNT(*)=4)').fetchone()[0], 104)
sys.exit(1 if fails else 0)
