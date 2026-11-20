import json, math, subprocess
coords = json.load(open('stadium_coords.json'))
coords = [(t,la,lo) for t,la,lo in coords if la is not None and t!='NRG Stadium']
coords.append(('NRG Stadium', 29.68472222, -95.41083333))
parts = ''.join(f'way(around:350,{la},{lo})[leisure=stadium];' for _,la,lo in coords)
q = '[out:json][timeout:60];(' + parts + ');out geom;'
r = subprocess.run(['curl','-s','--max-time','100','-A','WindFootballResearch/0.1',
                    '--data-urlencode','data='+q,'https://overpass-api.de/api/interpreter'],
                   capture_output=True, text=True)
d = json.loads(r.stdout)
els = d.get('elements',[])
print('elements:', len(els))
def nearest(lat,lon,pts):
    return min((( (p[0]-lat)**2 + (p[1]-lon)**2, i) for i,p in enumerate(pts)))[1]
axes={}
used=set()
for name,la,lo in coords:
    best=None; bestd=1e9
    for i,e in enumerate(els):
        if i in used: continue
        pts=[(p['lat'],p['lon']) for p in e['geometry']]
        clat=sum(p[0] for p in pts)/len(pts); clon=sum(p[1] for p in pts)/len(pts)
        dd=(clat-la)**2+(clon-lo)**2
        if dd<bestd: bestd=dd; best=i
    if best is None: axes[name]=None; continue
    used.add(best)
    pts=[(p['lat'],p['lon']) for p in els[best]['geometry']]
    n=len(pts); mlat=sum(p[0] for p in pts)/n; mlon=sum(p[1] for p in pts)/n
    xs=[(p[1]-mlon)*111320*math.cos(math.radians(mlat)) for p in pts]
    ys=[(p[0]-mlat)*110574 for p in pts]
    sxx=sum(x*x for x in xs)/n; syy=sum(y*y for y in ys)/n; sxy=sum(x*y for x,y in zip(xs,ys))/n
    axes[name]=round((90-0.5*math.degrees(math.atan2(2*sxy,sxx-syy)))%180,1)
for k in sorted(axes): print(k, axes[k])
json.dump(axes, open('stadium_axes.json','w'))
