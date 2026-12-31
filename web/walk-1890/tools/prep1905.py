"""Turn the 1905 sheet exports into town.json for the 3D page. A sibling of prep.py, which does 1890.
usage: prep1905.py SITE_DIR OUT_DIR BLOCKS_JSON   (SITE_DIR = browser-map-multi/site, BLOCKS_JSON = the 1890 blocks)
Block corners, shores, the boardwalk, brooks and tracks were read by hand off the joined sheets: lines1905.py."""
import json,math,sys
import numpy as np
from PIL import Image
from shapely.geometry import Polygon,Point,LineString,box
from shapely.ops import unary_union
from shapely import affinity
SITE,OUT,BLK=sys.argv[1:4]
from multiprocessing import Pool
from functools import cached_property
sys.path.insert(0,__file__.rsplit('/',1)[0])
import streets,lines1905 as Y
K=4300/1700
meta={m['label']:m for m in json.load(open(SITE+'/sheets-1905.json')) if 'key' in m}
LON0,LAT0=-74.0112,40.2163
KX=111320*math.cos(math.radians(LAT0));KY=111050
def xy(lon,lat):return((lon-LON0)*KX,-(lat-LAT0)*KY)      # x east, z south, metres
class Sheet:
    def __init__(s,l):
        s.l=l;(so,w),(n,e)=meta[l]['bounds'];s.W,s.H=Image.open(f'{SITE}/asbury_1905_s{l}/scan.webp').size;s.x0,s.z0=xy(w,n);x1,z1=xy(e,so);s.sx=(x1-s.x0)/s.W;s.sz=(z1-s.z0)/s.H
    @cached_property
    def im(s):return Image.open(f'{SITE}/asbury_1905_s{s.l}/scan.webp').convert('RGB')
    @cached_property
    def g(s):return np.asarray(s.im).mean(2).astype(np.uint8)
    def m(s,px,py):return(round(s.x0+px*s.sx,2),round(s.z0+py*s.sz,2))
    def px(s,x,z):return((x-s.x0)/s.sx,(z-s.z0)/s.sz)
LS=list(meta)
S={l:Sheet(l) for l in LS}
BJ=json.load(open(BLK));blocks=Y.blocks([[tuple(p) for p in b] for b in BJ['blocks']])
hyd=[]
deck=unary_union([Polygon(d).buffer(0) for d in Y.DECK])
import re
signs=[]
FIX={'1905-22-0116':3}    # high school: the sheet prints 3B; the 5 that was read is the entrance tower's
B=[]
DUP=0;TRIM=0;STRIPE=[]
for l in LS:
    for f in json.load(open(f'{SITE}/asbury_1905_s{l}/buildings.json'))['features']:
        g=Polygon([xy(*c) for c in f['geometry']['coordinates'][0]]).buffer(0)
        if g.geom_type!='Polygon':g=max(g.geoms,key=lambda q:q.area)
        if g.distance(deck)<1:                       # the boardwalk's painted stripes were traced as thin outlines, alone or stuck to a building
            o=g.buffer(-.85,join_style=2).buffer(.85,join_style=2);o=max(getattr(o,'geoms',[o]),key=lambda q:q.area)
            if o.is_empty or o.area<3 or o.area<.35*g.area and o.area<9:STRIPE.append(f['properties']['id']);continue
            if o.area<.97*g.area:TRIM+=1;g=o
        s=g.simplify(.45)
        if s.geom_type!='Polygon' or s.is_empty or not s.is_valid:s=g
        if any(q[0]!=l and q[2].distance(s)==0 and q[2].contains(s.centroid) and s.contains(q[2].centroid) and .5<q[2].area/s.area<2 for q in B):DUP+=1;continue
        B.append((l,f['properties'],s))
polys=[b[2] for b in B]
from shapely.strtree import STRtree
tree=STRtree(polys);bp=[Polygon(b) for b in blocks];blines=[p.exterior for p in bp]
# 
def dark(sh,p,q,n=None):
    """share of a line that is inked, allowing a pixel either side"""
    a=np.array(sh.px(*p));b=np.array(sh.px(*q));L=np.hypot(*(b-a));n=max(8,int(L));t=np.linspace(0,1,n)[:,None];pt=a+(b-a)*t
    nr=np.array([-(b-a)[1],(b-a)[0]])/max(L,1e-6);best=np.full(n,255.)
    for o in(-1,0,1):
        i=np.clip((pt+nr*o).round().astype(int),0,[sh.W-1,sh.H-1]);best=np.minimum(best,sh.g[i[:,1],i[:,0]])
    return float((best<150).mean())
def ccw(r):   # exterior so that the outward normal of a->b is (dz,-dx)
    p=Polygon(r);c=list(p.exterior.coords)[:-1]
    return c if p.exterior.is_ccw else c[::-1]
def rects(g):
    """cover a footprint with a few rectangles, for pitched roofs"""
    c=list(g.exterior.coords);H={}
    for a,b in zip(c,c[1:]):
        d=math.hypot(b[0]-a[0],b[1]-a[1]);an=round(math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))%90)%90
        for k in(-2,-1,0,1,2):H[(an+k)%90]=H.get((an+k)%90,0)+d*(3-abs(k))
    ang=max(H,key=H.get);o=(g.centroid.x,g.centroid.y);r=affinity.rotate(g,-ang,origin=o)
    x0,y0,x1,y1=r.bounds;q=.25;W=int((x1-x0)/q)+1;Hh=int((y1-y0)/q)+1
    from PIL import ImageDraw
    im=Image.new('1',(W,Hh));ImageDraw.Draw(im).polygon([((x-x0)/q,(y-y0)/q) for x,y in r.exterior.coords],fill=1)
    M=np.asarray(im).copy();left=M.copy();out=[]
    for _ in range(4):
        h=np.zeros(W,int);best=(0,)
        for y in range(Hh):
            h=np.where(left[y],h+1,0);st=[]
            for x in range(W+1):
                cur=h[x] if x<W else 0;s0=x
                while st and st[-1][1]>=cur:
                    s0,hh=st.pop();A=hh*(x-s0)
                    if A>best[0]:best=(A,s0,y-hh+1,x,y+1)
                st.append((s0,cur))
        if best[0]*q*q<6:break
        A,a,b,c2,d=best
        if min(c2-a,d-b)*q<1.8:break
        left[b:d,a:c2]=0;a0,b0,c0,d0=a,b,c2,d
        if out:                                   # run the wing in under the main roof
            m=out[0]
            if c2-a>=0 and M[b:d,a:c2].all():
                while a>0 and M[b:d,a-1].all() and a>(m[0]+m[2])/2:a-=1
                while c2<W and M[b:d,c2].all() and c2<(m[0]+m[2])/2:c2+=1
                if (a,c2)==(a0,c0):
                    while b>0 and M[b-1,a:c2].all() and b>(m[1]+m[3])/2:b-=1
                    while d<Hh and M[d,a:c2].all() and d<(m[1]+m[3])/2:d+=1
        out.append((a,b,c2,d))
    res=[]
    for a,b,c2,d in out:
        p=affinity.rotate(box(x0+a*q,y0+b*q,x0+c2*q,y0+d*q),ang,origin=o);w=(c2-a)*q;h=(d-b)*q
        res.append([round(p.centroid.x,2),round(p.centroid.y,2),round(w,2),round(h,2),round(math.radians(ang),4)])
    return res
def one(i):
    l,p,g=B[i]
    sh=S[l];r=ccw(g.exterior.coords);n=len(r);bi=min(range(len(bp)),key=lambda k:bp[k].distance(g.centroid));edges=[];strips=[]
    near=[polys[j] for j in tree.query(g.buffer(30)) if j!=i]
    for a,b in zip(r,r[1:]+r[:1]):
        L=math.hypot(b[0]-a[0],b[1]-a[1]);fr=-1;mx,mz=(a[0]+b[0])/2,(a[1]+b[1])/2
        if L>1:
            nx,nz=(b[1]-a[1])/L,-(b[0]-a[0])/L;mx,mz=(a[0]+b[0])/2,(a[1]+b[1])/2
            ray=LineString([(mx-nx*3,mz-nz*3),(mx+nx*22,mz+nz*22)]);hit=ray.intersection(blines[bi])
            if not hit.is_empty:
                d=Point(mx,mz).distance(hit);ox,oz=(mx+nx*.8,mz+nz*.8)
                path=LineString([(ox,oz),(mx+nx*max(d,1),mz+nz*max(d,1))])
                if d<22 and not any(q.intersects(path) for q in near):fr=round(d,1)
            if p['material']!='brick' and L>2.5 and p['use'] not in('stable','shed'):
                def line(d,t0,t1):return((a[0]+(b[0]-a[0])*t0-nx*d,a[1]+(b[1]-a[1])*t0-nz*d),(a[0]+(b[0]-a[0])*t1-nx*d,a[1]+(b[1]-a[1])*t1-nz*d))
                f0=max(dark(sh,*line(d,.06,.94)) for d in np.arange(-.45,.46,.1))
                if f0<.88:
                    bd=max(((dark(sh,*line(d,.3,.7)),-d) for d in np.arange(1.1,4.2,.1)),default=(0,0))
                    if bd[0]>.93:strips.append((Polygon([a,b,line(-bd[1],1,1)[0],line(-bd[1],0,0)[0]]).buffer(.05),-bd[1]))
            if fr<0 and L>1.5 and deck.distance(g)<4 and deck.contains(Point(mx+nx*2.5,mz+nz*2.5)) and not any(q.contains(Point(mx+nx*2.5,mz+nz*2.5)) for q in near):fr=3.
        edges.append(fr)
    main=g;por=[]
    if strips:
        m=g.difference(unary_union([s[0] for s in strips])).buffer(-.25,join_style=2).buffer(.25,join_style=2)
        if m.geom_type=='MultiPolygon':m=max(m.geoms,key=lambda q:q.area)
        if not m.is_empty and m.area>.45*g.area and m.area>12:
            m=m.simplify(.3);main=m
            rest=g.difference(m).buffer(-.3,join_style=2).buffer(.3,join_style=2).simplify(.3)
            for q in getattr(rest,'geoms',[rest]):
                if not q.is_empty and q.geom_type=='Polygon' and q.area>2:por.append(q)
    if por:
        mr=ccw(main.exterior.coords);old=list(zip(zip(r,r[1:]+r[:1]),edges));edges=[]
        for a,b in zip(mr,mr[1:]+mr[:1]):   # carry street frontage over to the wall behind the porch
            L=math.hypot(b[0]-a[0],b[1]-a[1]);best=-1
            for (c,d),fr in old:
                L2=math.hypot(d[0]-c[0],d[1]-c[1])
                if fr<0 or L<1:continue
                if ((b[0]-a[0])*(d[0]-c[0])+(b[1]-a[1])*(d[1]-c[1]))/(L*L2)>.96 and LineString([a,b]).distance(LineString([c,d]))<4.6:best=fr
            edges.append(best)
        r=mr
    R=lambda q:[[round(x,2),round(z,2)] for x,z in q]
    o=dict(id='1905-'+p['id'].split('_s')[1],m=p['material'],r=R(r),e=edges,b=bi)
    for k,s in(('s','stories'),('u','use'),('n','name'),('a','address')):
        if p[s] is not None:o[k]=p[s];o[k+'c']=p[s+'_confidence']
        if p[s+'_model']=='human':o[k+'c']=2
    if o['id'] in FIX:o['s']=FIX[o['id']];o['sc']=2
    if p.get('lot') is not None:o['l']=p['lot']
    if p.get('to_check'):o['x']=p['to_check']
    if p.get('review')=='checked':o['k']=1      # looked at again on the scan by Claude, not by a person
    if bi==len(bp)-2:o['t']=1                   # sheet 24 prints OCEAN GROVE TENTING GROUNDS over these
    if por:o['p']=[R(ccw(q.exterior.coords)) for q in por];o['f']=R(ccw(g.exterior.coords))
    o['q']=rects(main)
    return o
def sheet(l):return [(i,one(i)) for i in range(len(B)) if B[i][0]==l]
with Pool(4) as pool:out=[o for _,o in sorted((q for r in pool.imap_unordered(sheet,LS) for q in r),key=lambda t:t[0])]
np_=sum('p' in o for o in out)
# signs for the sheets nobody has placed by hand: the building's own name or use, on its widest street wall
SAY=[(r'chin\w* laun\w*','CHINESE LAUNDRY'),(r'chine laundry','CHINESE LAUNDRY'),(r"steam laund",'STEAM LAUNDRY'),(r'laundr?y','LAUNDRY'),(r'boardg?.?g?\. stables','BOARDING STABLES'),(r'livery','LIVERY STABLE'),(r'drugs; cafe','DRUGS · CAFE'),(r'drugs','DRUGS'),(r'restaurant|^rest\.','RESTAURANT'),(r'ice cream','ICE CREAM'),(r'bakery','BAKERY'),(r'confec','CONFECTIONERY'),(r'\bgro\.','GROCERIES'),(r'photo','PHOTO.'),(r"bill'ds",'BILLIARDS'),(r'printing','PRINTING'),(r'b\. & s\.','BOOTS & SHOES'),(r'hay & feed','HAY & FEED'),(r'flour & feed','FLOUR & FEED'),(r'furniture','FURNITURE'),(r'paint shop','PAINT SHOP'),(r'stone cutting','STONE CUTTING'),(r'slate roofer','SLATE ROOFER'),(r'police station','POLICE STATION'),(r'public school','PUBLIC SCHOOL'),(r'public library','PUBLIC LIBRARY'),(r'merry go round','MERRY GO ROUND'),(r'carrousel','CARROUSEL'),(r'feed mill','FEED MILL'),(r"carp.*shop",'CARPENTER SHOP'),(r'undertak','UNDERTAKER'),(r'bath house','HOT & COLD WATER BATHS'),(r'camera obscura','CAMERA OBSCURA'),(r'japanese auction','JAPANESE AUCTION'),(r'pavilion','PAVILION'),(r'bicycle','BICYCLES'),(r'grocery','GROCERIES'),(r'milk depot','MILK DEPOT'),(r'barber','BARBER'),(r'cobbler','COBBLER'),(r'plumber','PLUMBER'),(r'hardware','HARDWARE'),(r'tailor','TAILOR'),(r'harness','HARNESS'),(r'tin shop','TIN SHOP'),(r'bank','BANK'),(r'paints','PAINTS & OILS'),(r'machine shop','MACHINE SHOP'),(r'^inn$','INN'),(r'hall$','HALL'),(r'office','OFFICE')]
for i,o in enumerate(out):
    n=o.get('n');u=o.get('u') or '';fr=[(math.hypot(a[0]-b[0],a[1]-b[1])-e*.35,j) for j,(a,b,e) in enumerate(zip(o['r'],o['r'][1:]+o['r'][:1],o['e'])) if e>=0]
    if not fr:continue
    t=n.upper().replace("PRESBYTER'N",'PRESBYTERIAN').replace('EPISC.','EPISCOPAL') if n else next((w for r,w in SAY if re.search(r,u)),'')
    no=(o.get('a') or '') if ('store' in u or t) and not(n and not u) else ''
    if not t and not no:continue
    w,j=max(fr);a,b=o['r'][j],(o['r']+o['r'][:1])[j+1];L=math.hypot(a[0]-b[0],a[1]-b[1])
    if L<2:continue
    signs.append(dict(n=no.split(';')[0].strip(),t=t,b=i,e=j,o=round(L/2,2)))
bu=unary_union(bp);papers=[Polygon(d['paper']).buffer(.2) for d in {l:d for l,_,d in json.load(open(__file__.rsplit('/',1)[0]+'/comps1905.json'))}.values()];pap=unary_union(papers)
today=json.load(open(SITE+'/today.json'));wat={k:Polygon([xy(*c) for c in r]).buffer(0) for k,r in today['water'].items()}
fence=bu.buffer(9)
def big(g):return max(getattr(g,'geoms',[g]),key=lambda q:q.area)
wes=Polygon(Y.WESLEY).buffer(0);sun=Polygon(Y.SUNSET_E).buffer(0);sunw=Polygon(Y.SUNSET_W).buffer(0)
sea=big(Polygon(Y.SEA+[(1900,Y.SEA[-1][1]),(1900,-1800),(1262,-1800)]).buffer(0))
# Deal Lake: the south shore as drawn in 1905, and today's lake beyond the sheets
deal=[Polygon(d).buffer(0) for d in Y.DEAL]
cov=big(unary_union([pap.buffer(.5),deck.buffer(2),bu.buffer(6),sun.buffer(12),sunw.buffer(12),wes.buffer(8)]).buffer(45,join_style=2).buffer(-45,join_style=2))
cov=Polygon(big(cov).exterior)
sand=sea.buffer(62).intersection(cov).difference(sea).difference(bu.buffer(26)).buffer(-.5).simplify(1)
main_=Polygon()
waters=[wes,sun,deal[0],sea,sunw]+deal[1:]
print('stripes left out',len(STRIPE),STRIPE,'stripes cut off',TRIM);print('dups',DUP,'waters',[round(w.area) for w in waters],'sand',round(sand.area),'cover',round(cov.area))
R=lambda q:[[round(x,2),round(z,2)] for x,z in list(q.exterior.coords)[:-1]]
stl=[(n,LineString(p)) for n,p in Y.lines(streets.lines())];old=json.load(open(__file__.rsplit('/',1)[0]+'/old_names.json'))
names=[]
for bi,b in enumerate(blocks):
    if bi<19:names.append([n.replace('Sewell','Sewall') for n in old[bi]]);continue
    p=Polygon(b);cc=1 if p.exterior.is_ccw else -1;nm=[]
    for a,c in zip(b,b[1:]+b[:1]):
        L=math.hypot(c[0]-a[0],c[1]-a[1]);best=(17,'')
        if L>6:
            q=Point((a[0]+c[0])/2+(c[1]-a[1])/L*12*cc,(a[1]+c[1])/2-(c[0]-a[0])/L*12*cc)
            for n,l in stl:
                d=l.distance(q)
                if d<best[0]:
                    t=l.project(q);u,v=l.interpolate(max(0,t-4)),l.interpolate(t+4);M_=math.hypot(v.x-u.x,v.y-u.y) or 1
                    if abs((v.x-u.x)*(c[0]-a[0])+(v.y-u.y)*(c[1]-a[1]))/(M_*L)>.8:best=(d,n)
        nm.append(best[1])
    names.append(nm)
RAIL=Y.RAIL
rn=lambda q:[[round(x,2),round(z,2)] for x,z in list(q.coords)[:-1]]
ph=lambda g:[[rn(q.exterior)]+[rn(h) for h in q.interiors if Polygon(h).area>3] for q in getattr(g,'geoms',[g]) if q.geom_type=='Polygon' and q.area>3]
walk_=unary_union([p.buffer(3.6,join_style=2,mitre_limit=2) for p in bp]).intersection(cov)
lakeP=unary_union([w.buffer(.01) for w in waters])
road=unary_union([p.buffer(23,join_style=2,mitre_limit=2) for p in bp]+[LineString(RAIL).buffer(16),deck.buffer(9)]).buffer(15).buffer(-15).intersection(cov).difference(walk_.buffer(-.3)).difference(lakeP.buffer(4))
loops=[rn(p.buffer(1.9,join_style=2,mitre_limit=2).exterior) for p in bp]
drive=[rn(p.buffer(7.6).simplify(.3).exterior) for p in bp]
ax=[(lambda i:((i.bounds[0]+i.bounds[2])/2,z,i.bounds[2]-i.bounds[0]))(max(getattr(j,'geoms',[j]),key=lambda t:t.length)) for z in range(-1330,130,20) for j in[Polygon(Y.DECK[0]).buffer(0).intersection(LineString([(0,z),(2000,z)]))] if not j.is_empty]
stroll=[]
for i in range(0,len(ax)-9,9):
    seg=ax[i:i+10];stroll.append([[round(x-min(w_,18)*.25,2),z] for x,z,w_ in seg]+[[round(x+min(w_,18)*.25,2),z] for x,z,w_ in seg[::-1]])
# printed on sheet 24 at the Palace: FERRIS WHEEL 67' DIA., with the slot it turned in
s_=S['24'];k_=s_.W/1500;wa,wb=s_.m((530+580/8.6)*k_,(630+520/8.6)*k_),s_.m((530+705/8.6)*k_,(630+1015/8.6)*k_)
wheel=[round((wa[0]+wb[0])/2,2),round((wa[1]+wb[1])/2,2),round(math.atan2(wb[1]-wa[1],wb[0]-wa[0]),4),round(67*.3048/2,2)]
town=dict(wheel=wheel,stroll=stroll,year=1905,pre='1905-',deck=[ph(Polygon(d).buffer(0))[0] for d in Y.DECK],isles=[[R(Polygon(i))] for i in Y.ISLES],brooks=Y.BROOKS,names=names,walk=ph(walk_.simplify(.05)),road=ph(road.simplify(.1)),yard=[ph(p.intersection(cov)) for p in bp],land=ph(cov.difference(lakeP)),loops=loops,drive=drive,origin=[LON0,LAT0],blocks=blocks,waters=[R(w) for w in waters],sand=ph(sand),rail=RAIL,brook=[],cover=R(cov.simplify(.5)),hydrants=hyd,signs=signs,buildings=out,
 sheets=[dict(l=s.l,x0=round(s.x0,2),z0=round(s.z0,2),w=round(s.W*s.sx,2),h=round(s.H*s.sz,2)) for s in S.values()])
json.dump(town,open(OUT+'/1905-town.json','w'),separators=(',',':'),ensure_ascii=False)
print(len(out),'buildings',np_,'with porches',len(signs),'signs',sum(len(o['r']) for o in out),'corners')
# proof
from PIL import ImageDraw
def proof(l):
    s=S[l];im=s.im.copy();d=ImageDraw.Draw(im);f=lambda q:[tuple(s.px(*c)) for c in q]
    for b,nm in zip(blocks,names):
        d.line(f(b+b[:1]),fill=(0,120,255),width=5)
        for a,c,n in zip(b,b[1:]+b[:1],nm):d.text(f([((a[0]+c[0])/2,(a[1]+c[1])/2)])[0],n or '-',fill=(200,0,200),font_size=44)
    for o in out:
        d.line(f(o['r']+o['r'][:1]),fill=(220,0,0),width=3)
        for q in o.get('p',[]):d.line(f(q+q[:1]),fill=(160,0,220),width=6)
    for g_ in signs:
        o=out[g_['b']];a=o['r'][g_['e']];b=(o['r']+o['r'][:1])[g_['e']+1];L=math.hypot(b[0]-a[0],b[1]-a[1]);t=g_['o']/L
        x,y=s.px(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t);d.ellipse([x-12,y-12,x+12,y+12],fill=(0,160,60))
    im.resize((1500,int(1500*im.height/im.width))).save(f'{OUT}/proof{l}.jpg',quality=85)
with Pool(3) as pool:pool.map(proof,LS)
