"""Build data/game-data.json from the MTA subway GTFS feed in raw/gtfs (see scripts/fetch_gtfs.sh)."""
import csv, collections, json, math, sys
import os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G=os.path.join(ROOT,'raw','gtfs')+os.sep
OUT=os.path.join(ROOT,'data')+os.sep

# ---------- stations ----------
stops=list(csv.DictReader(open(G+'stops.txt')))
parents={}
for r in stops:
    if r['location_type']=='1':
        parents[r['stop_id']]=dict(id=r['stop_id'],name=r['stop_name'],lat=float(r['stop_lat']),lon=float(r['stop_lon']))
child2parent={r['stop_id']:r['parent_station'] for r in stops if r['parent_station']}

# ---------- routes ----------
routes={}
for r in csv.DictReader(open(G+'routes.txt')):
    routes[r['route_id']]=dict(id=r['route_id'],label=r['route_short_name'],color=r['route_color'] or '808183',text=r['route_text_color'] or 'FFFFFF',sort=r['route_sort_order'])
# express variants share the base bullet
LABEL={rid:rt['label'] for rid,rt in routes.items()}
LABEL.update({'FX':'F','6X':'6','7X':'7'})

trips={r['trip_id']:r for r in csv.DictReader(open(G+'trips.txt'))}

# ---------- weekday daytime service per station ----------
def secs(t):
    h,m,s=t.split(':'); return int(h)*3600+int(m)*60+int(s)
day=collections.Counter(); allc=collections.Counter()
with open(G+'stop_times.txt') as f:
    rd=csv.reader(f); hdr=next(rd)
    it=hdr.index('trip_id'); isid=hdr.index('stop_id'); idep=hdr.index('departure_time')
    for row in rd:
        t=trips[row[it]]; p=child2parent.get(row[isid],row[isid]); rid=t['route_id']
        allc[(p,rid)]+=1
        if t['service_id']=='Weekday':
            s=secs(row[idep])
            if 6*3600<=s<21*3600: day[(p,rid)]+=1
station_routes=collections.defaultdict(set); station_routes_all=collections.defaultdict(set)
for (p,rid),n in day.items():
    if n>=12: station_routes[p].add(LABEL[rid])
for (p,rid),n in allc.items():
    station_routes_all[p].add(LABEL[rid])
for p in parents:
    if not station_routes[p]:
        station_routes[p]=set(station_routes_all[p])
        print('no daytime routes, using all-time:',p,parents[p]['name'],sorted(station_routes[p]),file=sys.stderr)

# ---------- complexes (in-station transfers) ----------
par={p:p for p in parents}
def find(a):
    while par[a]!=a:
        par[a]=par[par[a]]; a=par[a]
    return a
for t in csv.DictReader(open(G+'transfers.txt')):
    a,b=t['from_stop_id'],t['to_stop_id']
    if a!=b and a in par and b in par:
        ra,rb=find(a),find(b)
        if ra!=rb: par[ra]=rb
groups=collections.defaultdict(list)
for p in parents: groups[find(p)].append(p)

ORDER='1 2 3 4 5 6 7 A C E B D F M G J Z L N Q R W S SIR'.split()
def rkey(l): return ORDER.index(l) if l in ORDER else 99

station_list=sorted(parents)  # stable order by GTFS id
sidx={p:i for i,p in enumerate(station_list)}
complexes=[]
for root,members in groups.items():
    members=sorted(members,key=lambda p:(-len(station_routes[p]),p))
    names=[]
    for p in members:
        n=parents[p]['name']
        if n not in names: names.append(n)
    rts=sorted(set().union(*[station_routes[p] for p in members]),key=rkey)
    complexes.append(dict(name=' / '.join(names),st=sorted(sidx[p] for p in members),r=rts,sir=all(station_routes[p]<= {'SIR'} for p in members)))
complexes.sort(key=lambda c:min(station_list[i] for i in c['st']))

# ---------- line shapes: typical weekday daytime service ----------
LAT0=math.radians(40.72)
KX=111320*math.cos(LAT0); KY=110540
def xy(lat,lon): return (lon*KX, lat*KY)
shapes=collections.defaultdict(list)
with open(G+'shapes.txt') as f:
    for r in csv.DictReader(f):
        shapes[r['shape_id']].append((int(r['shape_pt_sequence']),float(r['shape_pt_lat']),float(r['shape_pt_lon'])))
for k in shapes: shapes[k]=[(la,lo) for _,la,lo in sorted(shapes[k])]

# first departure of each trip, to keep only shapes that weekday daytime trains really use
first_dep=collections.defaultdict(lambda: 10**9)
with open(G+'stop_times.txt') as f:
    rd=csv.reader(f); hdr=next(rd); it=hdr.index('trip_id'); idep=hdr.index('departure_time')
    for row in rd:
        sx=secs(row[idep])
        if sx<first_dep[row[it]]: first_dep[row[it]]=sx
SKIP_ROUTES={'FX','6X','7X','Z'}   # express/skip-stop variants run in the same corridor as their base route
day_shapes=collections.defaultdict(collections.Counter)
for tid,t in trips.items():
    if t['route_id'] in SKIP_ROUTES: continue
    if t['service_id']=='Weekday' and 6*3600<=first_dep[tid]<21*3600: day_shapes[t['route_id']][t['shape_id']]+=1
typical={}
for rid,c in day_shapes.items():
    mc=max(c.values())
    typical[rid]=[shp for shp,n in c.most_common() if n>=max(8,0.12*mc)]

def rdp(pts,eps):
    if len(pts)<3: return pts
    keep=[False]*len(pts); keep[0]=keep[-1]=True
    stack=[(0,len(pts)-1)]
    P=[xy(*p) for p in pts]
    while stack:
        a,b=stack.pop()
        ax,ay=P[a]; bx,by=P[b]; dx,dy=bx-ax,by-ay; L2=dx*dx+dy*dy
        best=-1; bi=-1
        for i in range(a+1,b):
            px,py=P[i]
            if L2==0: d=math.hypot(px-ax,py-ay)
            else:
                t=max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L2)); d=math.hypot(px-(ax+t*dx),py-(ay+t*dy))
            if d>best: best=d; bi=i
        if best>eps:
            keep[bi]=True; stack.append((a,bi)); stack.append((bi,b))
    return [p for p,k in zip(pts,keep) if k]

def densify(pts,step=25):
    out=[]
    for (la1,lo1),(la2,lo2) in zip(pts,pts[1:]):
        x1,y1=xy(la1,lo1); x2,y2=xy(la2,lo2); d=math.hypot(x2-x1,y2-y1); n=max(1,int(d//step))
        for k in range(n): out.append((la1+(la2-la1)*k/n, lo1+(lo2-lo1)*k/n))
    out.append(pts[-1]); return out

class SegIndex:
    def __init__(s,cell=120): s.cell=cell; s.g=collections.defaultdict(list)
    def add(s,pts,tag=None):
        P=[xy(*p) for p in pts]
        for a,b in zip(P,P[1:]):
            L=math.hypot(b[0]-a[0],b[1]-a[1]) or 1e-9
            u=((b[0]-a[0])/L,(b[1]-a[1])/L)
            xs=sorted([a[0],b[0]]); ys=sorted([a[1],b[1]])
            for cx in range(int(xs[0]//s.cell)-1,int(xs[1]//s.cell)+2):
                for cy in range(int(ys[0]//s.cell)-1,int(ys[1]//s.cell)+2):
                    s.g[(cx,cy)].append((a,b,u,tag))
    def query(s,p,tol):
        x,y=xy(*p)
        for a,b,u,tag in s.g.get((int(x//s.cell),int(y//s.cell)),()):
            dx,dy=b[0]-a[0],b[1]-a[1]; L2=dx*dx+dy*dy
            t=0 if L2==0 else max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/L2))
            d=math.hypot(x-(a[0]+t*dx),y-(a[1]+t*dy))
            if d<=tol: yield d,u,tag
    def near(s,p,tol):
        for _ in s.query(p,tol): return True
        return False

def plen(run):
    P=[xy(*p) for p in run]; return sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(P,P[1:]))

# 1) one polyline set per trunk color, each corridor drawn once per color
color_rid={}
color_polys=collections.defaultdict(list)
color_index=collections.defaultdict(SegIndex)
route_order=sorted(typical,key=lambda rid:-sum(day_shapes[rid].values()))
for rid in route_order:
    col=routes[rid]['color']; color_rid.setdefault(col,rid)
    for shp in typical[rid]:
        dense=densify(shapes[shp]); idx=color_index[col]
        cov=[idx.near(p,40) for p in dense]
        i=0
        while i<len(dense):
            if cov[i]: i+=1; continue
            j=i
            while j<len(dense) and not cov[j]: j+=1
            a=max(0,i-1); b=min(len(dense)-1,j)
            run=dense[a:b+1]
            if len(run)>=2 and plen(run)>=120:
                color_polys[col].append(run); idx.add(run)
            i=j

# 2) extend line ends to a terminal station that the shape stops short of
color_stations=collections.defaultdict(list)
for pid,st in parents.items():
    for lab in station_routes_all[pid]:
        for rid,rt in routes.items():
            if LABEL.get(rid)==lab: color_stations[rt['color']].append(st)
for col,polys in color_polys.items():
    for poly in polys:
        for end in (0,-1):
            e=poly[end]; ex,ey=xy(*e)
            best=None
            for st in color_stations[col]:
                sx,sy=xy(st['lat'],st['lon']); de=math.hypot(sx-ex,sy-ey)
                if 25<de<300 and not color_index[col].near((st['lat'],st['lon']),25):
                    if best is None or de<best[0]: best=(de,st)
            if best:
                pt=(best[1]['lat'],best[1]['lon'])
                if end==0: poly.insert(0,pt)
                else: poly.append(pt)

# 3) side-by-side lanes where different colors share a corridor (like the MTA map)
PREF=['A','B','N','1','4','7','G','J','L','SI']
order=[routes[r]['color'] for r in PREF if r in routes]
for col in color_polys:
    if col not in order: order.append(col)
all_index=SegIndex(cell=80)
for col,polys in color_polys.items():
    for poly in polys: all_index.add(densify(poly,25),col)
pieces=[]   # dicts: col, v (int half-lanes) or tv (transition [a,b]), pts, poly, seq
def mode_filter(vals,w):
    out=[]
    for i in range(len(vals)):
        win=vals[max(0,i-w):i+w+1]; out.append(collections.Counter(win).most_common(1)[0][0])
    return out
poly_id=0
for col,polys in color_polys.items():
    for poly in polys:
        poly_id+=1
        dense=densify(poly,25)
        P=[xy(*p) for p in dense]
        lanes=[]
        for i,p in enumerate(dense):
            a=P[max(0,i-1)]; b=P[min(len(P)-1,i+1)]
            L=math.hypot(b[0]-a[0],b[1]-a[1]) or 1e-9; u=((b[0]-a[0])/L,(b[1]-a[1])/L)
            share={col}
            for d,v,tag in all_index.query(p,38):
                if tag!=col and abs(u[0]*v[0]+u[1]*v[1])>0.85: share.add(tag)
            srt=sorted(share,key=order.index)
            lanes.append(2*srt.index(col)-(len(srt)-1))   # half-lane units
        lanes=mode_filter(lanes,4)
        runs=[]
        for v in lanes:
            if runs and runs[-1][0]==v: runs[-1][1]+=1
            else: runs.append([v,1])
        k=0
        while k<len(runs):
            if runs[k][1]<5 and len(runs)>1:
                tgt=k-1 if k>0 else k+1
                runs[tgt][1]+=runs[k][1]; runs.pop(k)
                m=[]
                for r in runs:
                    if m and m[-1][0]==r[0]: m[-1][1]+=r[1]
                    else: m.append(r)
                runs=m; k=0
            else: k+=1
        pos=0; seq=0
        for ri,(v,n) in enumerate(runs):
            lo=pos; hi=pos+n-1                      # inclusive indices of this run
            if ri>0: lo=pos                          # transition ends at dense[pos]
            seg=dense[lo:hi+1]
            if len(seg)>=2:
                pieces.append(dict(col=col,v=v,pts=rdp(seg,3.5),poly=poly_id,seq=seq)); seq+=1
            if ri+1<len(runs):
                pieces.append(dict(col=col,tv=[v,runs[ri+1][0]],pts=[dense[hi],dense[hi+1]],poly=poly_id,seq=seq)); seq+=1
            pos+=n

# orient shared pieces so that every color in a corridor uses the same "side" convention
def dirs(pts):
    P=[xy(*p) for p in pts]; out=[]
    for a,b in zip(P,P[1:]):
        L=math.hypot(b[0]-a[0],b[1]-a[1])
        if L>0: out.append(((a[0]+b[0])/2,(a[1]+b[1])/2,(b[0]-a[0])/L,(b[1]-a[1])/L,L))
    return out
shared=[i for i,pc in enumerate(pieces) if pc.get('v',0)!=0]
pidx=SegIndex(cell=80)
for i in shared: pidx.add(densify(pieces[i]['pts'],25),i)
votes=collections.defaultdict(float)
for i in shared:
    for p in densify(pieces[i]['pts'],50):
        pass
    D=densify(pieces[i]['pts'],25); PP=[xy(*q) for q in D]
    for k in range(0,len(D),2):
        a=PP[max(0,k-1)]; b=PP[min(len(PP)-1,k+1)]
        L=math.hypot(b[0]-a[0],b[1]-a[1]) or 1e-9; u=((b[0]-a[0])/L,(b[1]-a[1])/L)
        seen=set()
        for d,v,tag in pidx.query(D[k],40):
            if tag==i or tag in seen or pieces[tag]['col']==pieces[i]['col']: continue
            dot=u[0]*v[0]+u[1]*v[1]
            if abs(dot)>0.85: votes[(i,tag)]+=1 if dot>0 else -1; seen.add(tag)
nbrs=collections.defaultdict(list)
for (i,j),w in votes.items():
    if w!=0: nbrs[i].append((j,1 if w>0 else -1))
AX=(math.cos(math.radians(60)),-math.sin(math.radians(60)))   # in x-east / y-north coords: 60deg below east = SSE on screen
def overall(pts):
    a=xy(*pts[0]); b=xy(*pts[-1]); return (b[0]-a[0],b[1]-a[1])
orient={}
for i in sorted(shared,key=lambda i:-len(pieces[i]['pts'])):
    if i in orient: continue
    ov=overall(pieces[i]['pts']); orient[i]=1 if ov[0]*AX[0]+ov[1]*AX[1]>=0 else -1
    q=[i]
    while q:
        a=q.pop()
        for b,sg in nbrs[a]:
            if b not in orient: orient[b]=orient[a]*sg; q.append(b)
conflicts=sum(1 for (i,j),w in votes.items() if w!=0 and i in orient and j in orient and orient[i]*orient[j]*(1 if w>0 else -1)<0)
print('shared pieces',len(shared),'orientation conflicts',conflicts)
# apply: reverse reversed pieces; transitions keep polyline order with offsets in that frame
by_poly=collections.defaultdict(dict)
for i,pc in enumerate(pieces): by_poly[pc['poly']][pc['seq']]=i
out=[]
for i,pc in enumerate(pieces):
    if 'tv' in pc:
        seqs=by_poly[pc['poly']]
        prev=seqs.get(pc['seq']-1); nxt=seqs.get(pc['seq']+1)
        oa=orient.get(prev,1) if prev is not None else 1
        ob=orient.get(nxt,1) if nxt is not None else 1
        a,b=pc['tv']
        out.append((pc['col'],[a*oa,b*ob],pc['pts']))
    else:
        o=orient.get(i,1)
        pts=pc['pts'] if o==1 else pc['pts'][::-1]
        out.append((pc['col'],pc['v'],pts))
pieces=out
lines=[(color_rid[col],o,pts) for col,o,pts in pieces]
def enc(pts):
    out=[]; plat=plon=0
    for la,lo in pts:
        ila=round(la*1e5); ilo=round(lo*1e5)
        for v in (ila-plat, ilo-plon):
            v=~(v<<1) if v<0 else (v<<1)
            while v>=0x20:
                out.append(chr((0x20|(v&0x1f))+63)); v>>=5
            out.append(chr(v+63))
        plat,plon=ila,ilo
    return ''.join(out)

data=dict(
    v=1,
    source='MTA NYCT GTFS static (subway), feed of '+open(G+'feed_info.txt').read().splitlines()[1].split(',')[3] if False else 'MTA NYCT GTFS static (subway)',
    routes={rid:dict(l=rt['label'],c=rt['color'],t=rt['text']) for rid,rt in routes.items()},
    bullets={LABEL[rid]:dict(c=routes[rid]['color'],t=routes[rid]['text']) for rid in routes},
    lines=[dict(r=rid,p=enc(p),o=o) if o!=0 else dict(r=rid,p=enc(p)) for rid,o,p in lines],
    stations=[[station_list[i],parents[p]['name'],round(parents[p]['lat'],5),round(parents[p]['lon'],5),' '.join(sorted(station_routes[p],key=rkey))] for i,p in enumerate(station_list)],
    complexes=[[c['name'],c['st'],' '.join(c['r']),1 if c['sir'] else 0] for c in complexes],
)
# Puzzle targets: the L between 8 Av and Lorimer St (Metropolitan Av), L platforms only
L_SEGMENT=['L01','L02','L03','L05','L06','L08','L10']
data['targets']=[[parents[p]['name'],[sidx[p]],'L',0] for p in L_SEGMENT]
data['config']=dict(
    label='L train', storeKey='l-train-finder:v2:', perfectMi=0.03, scaleMi=0.35, homePad=0.1, maxPts=100,
    help=[
        'Each day there are 5 stops to find on the L train between 8 Av and Lorimer St (Metropolitan Av).',
        'Tap the station dot where you think the stop is, then press <b>Guess</b>. Only stations can be picked; tap another station to change your pick.',
        'The right station scores 100 points, for up to 500 a day. A wrong station scores less the farther it is from the right one: about half at a quarter mile.',
        'Transfer stations are drawn as one joined marker and count as one station, so any platform at 14 St-Union Sq counts for 14 St-Union Sq.',
        'The 7 stops are 8 Av, 6 Av, 14 St-Union Sq, 3 Av, 1 Av, Bedford Av and Lorimer St. New stops appear every day at midnight, New York time. Practice rounds don\'t count toward your stats.',
    ],
)
s=json.dumps(data,separators=(',',':'))
open(OUT+'game-data.json','w').write(s)
print('stations',len(data['stations']),'complexes',len(complexes),'lines',len(lines),'offset pieces',sum(1 for _,o,_p in lines if o!=0),'points',sum(len(p) for _,_o,p in lines),'bytes',len(s))
print(open(G+'feed_info.txt').read())
