#!/usr/bin/env python3
"""Fetch hourly weather for all 16 stadiums from the Open-Meteo archive API.
Free for non-commercial use (CC BY 4.0, attribution: Open-Meteo.com).
Paths are resolved relative to this script. Updates data/source_manifest.json
with each file's sha256, real fetch time and request URL."""
import json, os, subprocess, time, hashlib, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    coords = {t:(la,lo) for t,la,lo in json.load(open(os.path.join(ROOT,'data/stadium_coords.json'))) if la}
    coords['NRG Stadium'] = (29.68472222, -95.41083333)
    mp = os.path.join(ROOT,'data/source_manifest.json')
    man = json.load(open(mp)) if os.path.exists(mp) else {}
    for name,(la,lo) in sorted(coords.items()):
        safe = name.replace(' ','_').replace("'",'')
        url = (f'https://archive-api.open-meteo.com/v1/archive?latitude={la}&longitude={lo}'
               f'&start_date=2026-06-10&end_date=2026-07-20'
               f'&hourly=wind_speed_10m,wind_direction_10m,temperature_2m,relative_humidity_2m,precipitation'
               f'&timezone=auto&wind_speed_unit=kmh')
        r = subprocess.run(['curl','-s','--max-time','50',url], capture_output=True, text=True)
        d = json.loads(r.stdout)
        if 'hourly' not in d:
            raise SystemExit(f'fetch failed for {name}: {r.stdout[:200]}')
        p = os.path.join(ROOT,'raw',f'weather_{safe}.json')
        open(p,'w').write(json.dumps(d))
        man[f'raw/weather_{safe}.json'] = {
            'sha256': hashlib.sha256(open(p,'rb').read()).hexdigest(),
            'retrieved_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            'source_url': url}
        print('fetched', name, flush=True)
        time.sleep(1)
    json.dump(man, open(mp,'w'), indent=1)
    print('manifest updated')

if __name__ == '__main__':
    main()
