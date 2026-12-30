"""Turn the sheet exports into town.json for the 3D page.
usage: prep.py SITE_DIR OUT_DIR BLOCKS_JSON   (SITE_DIR = ../browser-map/site, BLOCKS_JSON from assemble.py)
Everything here comes off the 1890 sheets: outlines, readings, block lines, shoreline,
hydrants, where each shop label is printed, and which edges are drawn dashed (porches)."""
import json,math,os,sys,tempfile
import numpy as np
from PIL import Image
from shapely.geometry import Polygon,Point,LineString,box
from shapely.ops import unary_union
from shapely import affinity
SITE,OUT,BLK=sys.argv[1:4]
from multiprocessing import Pool
from functools import cached_property
sys.path.insert(0,__file__.rsplit('/',1)[0])
import streets
K=4300/1700
meta={m['label']:m for m in json.load(open(SITE+'/sheets.json')) if 'key' in m}
LON0,LAT0=-74.0112,40.2163
KX=111320*math.cos(math.radians(LAT0));KY=111050
def xy(lon,lat):return((lon-LON0)*KX,-(lat-LAT0)*KY)      # x east, z south, metres
class Sheet:
    def __init__(s,l):
        s.l=l;(so,w),(n,e)=meta[l]['bounds'];s.W,s.H=Image.open(f'{SITE}/asbury_1890_s{l}/scan.webp').size;s.x0,s.z0=xy(w,n);x1,z1=xy(e,so);s.sx=(x1-s.x0)/s.W;s.sz=(z1-s.z0)/s.H
    @cached_property
    def im(s):return Image.open(f'{SITE}/asbury_1890_s{s.l}/scan.webp').convert('RGB')
    @cached_property
    def g(s):return np.asarray(s.im).mean(2).astype(np.uint8)
    def m(s,px,py):return(round(s.x0+px*s.sx,2),round(s.z0+py*s.sz,2))
    def px(s,x,z):return((x-s.x0)/s.sx,(z-s.z0)/s.sz)
LS=['35','36']+[l for l in meta if l not in('35','36')]
S={l:Sheet(l) for l in LS}
# crops I read coordinates from: sheet, x scale, origin
C={'c1':('35',1.08113/1.5,80,440),'c2':('35',1/1.6,540,560),'c3':('35',1/1.6,240,170),'c4':('35',1/1.4,480,720),
   'c5':('35',1/1.15,980,480),'c6':('36',1/1.2,170,160),'c7':('36',1/1.4,930,980),'c8':('35',1/1.5,610,270),'p5':('35',K,0,0),'p6':('36',K,0,0)}
def at(c,x,y):
    l,f,ox,oy=C[c];return S[l].m(x*f+ox*K,y*f+oy*K)
def P(c,*pts):return[at(p[0],p[1],p[2]) if isinstance(p[0],str) else at(c,*p) for p in pts]
blocks=[P('c3',(310,32),(1533,378),(1300,1235),(55,885)),
 P('c1',(535,88),(1610,395),(1422,1097),(1345,1112),(330,832)),
 P('p5',(149,752),(258,782),(195,1005),(88,974)),P('p5',(284,790),(459,842),(399,1062),(219,1016)),
 P('c8',(243,37),(1833,490),(1612,1277),(17,835)),P('c2',(215,33),(1695,440),(1690,468),(15,755)),
 P('c4',(145,403),(1838,113),('p5',1102,956),('p5',458,1071)),
 P('p5',(1104,717),(1564,480),(1676,421),(1614,705),(1203,911)),P('p5',(1145,413),(1383,480),(1382,488),(1106,624),(1086,619)),
 P('c6',(443,22),(798,120),(620,770),(262,672)),P('c6',(887,145),('p6',631,252),('p6',574,468),(707,795)),
 P('c6',(198,917),('p6',551,550),('p6',494,766),(18,1568)),P('p6',(153,756),(470,847),(411,1062),(93,973)),
 P('p6',(686,267),(1124,386),(1064,603),(628,483)),P('p6',(609,565),(1040,685),(980,906),(550,780)),
 P('p6',(529,863),(957,987),(895,1208),(469,1083)),P('p6',(1179,404),(1612,523),(1555,740),(1121,620)),
 P('p6',(1097,702),(1525,825),(1464,1042),(1036,920)),
 P('p6',(1014,1001),(1440,1122),(1414,1220),(1335,1291),(1284,1319),(949,1221))]
lake=P('p5',(172,1152),(215,1133),(300,1130),(400,1126),(480,1143),(560,1160),(650,1165),(730,1143),(812,1128),(940,1124),(1040,1113),(1100,1070),(1160,1020),(1230,972),(1290,950),(1360,905),(1440,850),(1530,820),(1583,803),(1518,1030),(1440,1055),(1360,1095),(1280,1135),(1190,1170),(1100,1210),(1000,1250),(940,1285),(850,1305),(765,1316))
BJ=json.load(open(BLK));blocks=[[tuple(p) for p in b] for b in blocks]+[[tuple(p) for p in b] for b in BJ['blocks'][19:]]
cover_=[P('p5',(318,6),(1692,382),(1382,1490),(6,1102)),P('p6',(320,6),(1692,392),(1382,1532),(6,1145))]
hyd=P('p5',(235,378),(146,665),(63,958),(548,767),(1107,656),(796,1041),(1504,792))+P('p6',(243,377),(78,970),(627,506),(476,1108),(1119,641),(1341,1308))
G=''
SG='''c1 470 872 731 DRY GOODS|c1 580 905 729 |c1 645 925 727 |c1 715 940 725 |c1 418 600 208 INSURANCE OFFICE|c1 392 720 204 |c1 822 965 723 STEAM PRINTING
c1 870 975 721 |c1 915 988 719 INSURANCE OFFICE|c1 955 1000 717 BAKERY|c1 1035 1020 713-715 BOOTS & SHOES · RESTAURANT|c1 1095 1037 711 BARBER|c1 1150 1053 709 |c1 1200 1068 707 BOOTS & SHOES|c1 1255 1083 705 STOVES|c1 1310 1100 703 |c1 1385 1103 701 
c1 428 535 212 INSURANCE OFFICE|c1 443 475 214 DRUGS|c1 458 415 216 STATIONERY|c1 472 360 220 MUSIC|c1 505 325 224 PAINTS & HARDWARE|c1 505 260 226 HOUSE FURNISHINGS|c1 528 165 228 |c1 830 175 720 |c1 1050 235 718 STEAM PRINTING|c1 1170 270 712-716 CENTRAL HALL|c1 1505 790 205-207 
c1 270 1190 172-174 CLOTHING · DRY GOODS · NOTIONS|c1 420 1143 - BOOTS & SHOES|c1 220 1370 166 |c1 165 1450 162 |c1 148 1570 158 |c1 138 1620 154 JEWELRY|c1 118 1680 152 CIGARS|c1 85 1750 150 STOVES & TINWARE|c1 60 1840 148 CLOTHING · BOOTS & SHOES
c1 760 1245 722 DRUGS|c1 835 1265 720 MEAT|c1 955 1300 714 MEAT|c1 1015 1318 712 VEGETABLES|c1 1060 1345 708 WATCHMAKER|c1 1110 1360 706 INSURANCE OFFICE|c1 1157 1372 704 INSURANCE OFFICE|c1 1203 1385 - CANDY|c1 1270 1397 700 DRUGS|c1 1235 1720 105 1/2 RESTAURANT
c2 250 712 647 TIN WARE|c2 318 700 645 |c2 385 690 641-643 |c2 470 675 639 |c2 580 655 633-637 DRUGS|c2 725 630 629-631 |c2 820 615 627 |c2 925 595 623-625 |c2 1015 580 621 |c2 1090 568 619 |c2 1160 555 615-617 |c2 1235 543 613 CHINESE LAUNDRY|c2 1335 525 609-611 |c2 1430 508 607 |c2 1560 487 603-605 
c2 400 118 640 STEAM FIRE ENGINE HOUSE|c2 250 48 642 HOOK & LADDER|c2 550 128 636 |c2 610 145 634 MILLINERY|c2 715 175 630-632 PLUMBER|c2 910 225 624-626 THE DOILEY PRESS BLD'G|c2 1145 295 618 |c2 1295 335 614 |c2 140 335 208 PAINTS
c3 90 780 302 BANK|c3 105 892 - BANK|c3 180 908 733 |c3 230 925 731 |c3 275 938 729 |c3 370 965 725 POST OFFICE|c3 505 1005 721 U.S. EXPRESS CO.|c3 650 1045 719 BARBER|c3 730 1065 717 CONFECTIONERY|c3 820 1090 715 DRUGS|c3 900 1115 713 |c3 955 1130 711 OFFICE|c3 1035 1150 707-709 GROCERIES|c3 1145 1180 705 MONMOUTH TRUST CO.|c3 1245 1210 701-703 1ST NAT. BANK|c3 150 555 306 REAL ESTATE OFFICE|c3 1490 530 317 GROCERIES|c3 1430 402 700 TAILOR|c3 1085 305 704 SHOES
c4 170 420 636 BAKERY|c4 225 405 634 |c4 290 395 632 |c4 440 365 628-630 |c4 555 345 626 |c4 770 295 622 |c4 820 285 620 1/2 |c4 865 278 620 |c4 1530 150 608 |c4 1585 140 606 |c4 1640 132 604 |c4 60 770 110 |c4 75 715 112 |c4 62 850 108 OFFICE
c5 90 350 - BANK|c5 195 230 - OFFICES|c5 400 335 545 COMMERCIAL HOTEL|c5 500 315 - OFFICE|c5 650 278 541 |c5 700 258 539 |c5 735 238 537 |c5 425 665 554 |c5 480 640 552 CHINESE LAUNDRY|c5 525 615 548 |c5 585 590 546 1/2 |c5 650 575 546 |c5 690 558 544 |c5 740 535 542 |c5 780 512 540 1/2 OFFICE|c5 925 430 536 1/2 OFFICE|c5 965 405 536 R. COMPTON'S CIGAR FACTORY|c5 1235 272 528 DRUGS|c5 1455 155 522 |c5 1495 132 520 |c5 1535 110 518 |c5 1810 615 - LAKE AVE. HOTEL
c6 450 125 614 EMBLEY & HULICK · CARRIAGES|c6 425 225 612 PLAISTER CORNICING|c6 405 300 610 CARPENTER|c6 355 390 606 |c6 345 440 604 MEAT|c6 330 500 602 BARBER|c6 305 600 600 FLOUR & FEED|c6 330 657 719 FLOUR & FEED|c6 390 674 717 MEAT|c6 555 717 711 SHOES|c6 140 1160 508 DOWDY & PITCHER · CARRIAGES|c6 117 1270 506 CANDY & CIGARS|c6 80 1480 500 GROCERIES|c6 125 1568 713 GROCERIES|c6 325 1590 711 |c6 360 1600 709 |c6 540 1650 705-707 SMITH'S LIVERY
c7 120 865 525 DRUGS|c7 265 905 521 |c7 355 932 519 |c7 430 953 517 |c7 520 978 513 |c7 158 570 - GRAND OPERA HOUSE|c7 1170 1175 503-505 
c8 38 770 302 OFFICE|c8 60 690 304 |c8 82 600 306-308 |c8 110 500 312 CHINESE LAUNDRY|c8 130 440 314-316 |c8 215 890 623 BILLIARDS|c8 390 940 621 GROCERIES|c8 1755 750 309 |c8 225 130 324 
p6 491 742 - DRUGS|p6 150 940 400 HOTEL ASBURY|p6 1440 1036 501 GRAND AVE. HOTEL|p6 1480 960 517 GRAND AVE. HOTEL|p6 606 690 - PUBLIC SCHOOL|p6 482 1010 408 MEAT|p6 480 1080 412 |p6 512 895 414 BAKERY|p6 1140 598 605 BUTTER & EGGS|p6 1190 628 525 PIANOS|p6 1075 510 607 MEAT'''
import re
signs=[]
for t in re.split(r'[|\n]',SG):
    m=re.match(r"(\w\w) (\d+) (\d+) (-|[\d-]+(?: 1/2)?) ?(.*)$",t)
    if not m:raise SystemExit('bad sign '+t)
    c,x,y,no,txt=m.groups()
    if no=='-' and not txt:continue
    signs.append(dict(p=at(c,int(x),int(y)),n='' if no=='-' else no.replace(' 1/2','½'),t=txt))
B=[]
DUP=0
for l in LS:
    for f in json.load(open(f'{SITE}/asbury_1890_s{l}/buildings.json'))['features']:
        g=Polygon([xy(*c) for c in f['geometry']['coordinates'][0]]).buffer(0)
        if g.geom_type!='Polygon':g=max(g.geoms,key=lambda q:q.area)
        s=g.simplify(.45)
        if s.geom_type!='Polygon' or s.is_empty or not s.is_valid:s=g
        if l not in('35','36') and any(q[0]!=l and q[2].distance(s)==0 and q[2].contains(s.centroid) and s.contains(q[2].centroid) and .5<q[2].area/s.area<2 for q in B):DUP+=1;continue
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
        L=math.hypot(b[0]-a[0],b[1]-a[1]);fr=-1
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
    o=dict(id=p['id'].split('_s')[1],m=p['material'],r=R(r),e=edges,b=bi)
    for k,s in(('s','stories'),('u','use'),('n','name'),('a','address')):
        if p[s] is not None:o[k]=p[s];o[k+'c']=p[s+'_confidence']
        if p[s+'_model']=='human':o[k+'c']=2
    if p.get('lot') is not None:o['l']=p['lot']
    if p.get('to_check'):o['x']=p['to_check']
    if p.get('review')=='checked':o['k']=1      # looked at again on the scan by Claude, not by a person
    if por:o['p']=[R(ccw(q.exterior.coords)) for q in por];o['f']=R(ccw(g.exterior.coords))
    o['q']=rects(main)
    return o
def sheet(l):return [(i,one(i)) for i in range(len(B)) if B[i][0]==l]
with Pool(4) as pool:out=[o for _,o in sorted((q for r in pool.imap_unordered(sheet,LS) for q in r),key=lambda t:t[0])]
np_=sum('p' in o for o in out)
# hang each sign on the nearest street wall of the nearest building
for s in signs:
    pt=Point(s['p']);best=None
    for i,o in enumerate(out):
        if Point(o['r'][0]).distance(pt)>70:continue
        for j,(a,b) in enumerate(zip(o['r'],o['r'][1:]+o['r'][:1])):
            if o['e'][j]<0:continue
            d=LineString([a,b]).distance(pt)
            if best is None or d<best[0]:best=(d,i,j,round(LineString([a,b]).project(pt),2))
    if best[0]>7:print('far',best[0],s)
    s.update(b=best[1],e=best[2],o=best[3]);del s['p']
# signs for the sheets nobody has placed by hand: the building's own name or use, on its widest street wall
SAY=[(r'chin\w* laun\w*','CHINESE LAUNDRY'),(r"steam laund",'STEAM LAUNDRY'),(r'laundr?y','LAUNDRY'),(r'boardg?.?g?\. stables','BOARDING STABLES'),(r'livery','LIVERY STABLE'),(r'drugs; cafe','DRUGS · CAFE'),(r'drugs','DRUGS'),(r'restaurant|^rest\.','RESTAURANT'),(r'ice cream','ICE CREAM'),(r'bakery','BAKERY'),(r'confec','CONFECTIONERY'),(r'\bgro\.','GROCERIES'),(r'photo','PHOTO.'),(r"bill'ds",'BILLIARDS'),(r'printing','PRINTING'),(r'b\. & s\.','BOOTS & SHOES'),(r'hay & feed','HAY & FEED'),(r'flour & feed','FLOUR & FEED'),(r'furniture','FURNITURE'),(r'paint shop','PAINT SHOP'),(r'stone cutting','STONE CUTTING'),(r'slate roofer','SLATE ROOFER'),(r'police station','POLICE STATION'),(r'public school','PUBLIC SCHOOL'),(r'public library','PUBLIC LIBRARY'),(r'merry go round','MERRY GO ROUND'),(r'carrousel','CARROUSEL'),(r'feed mill','FEED MILL'),(r"carp.*shop",'CARPENTER SHOP'),(r'undertak','UNDERTAKER'),(r'bath house','HOT & COLD WATER BATHS'),(r'office','OFFICE')]
for i,o in enumerate(out):
    if o['id'][:2] in('35','36'):continue
    n=o.get('n');u=o.get('u') or '';fr=[(math.hypot(a[0]-b[0],a[1]-b[1])-e*.35,j) for j,(a,b,e) in enumerate(zip(o['r'],o['r'][1:]+o['r'][:1],o['e'])) if e>=0]
    if not fr:continue
    t=n.upper().replace("PRESBYTER'N",'PRESBYTERIAN').replace('EPISC.','EPISCOPAL') if n else next((w for r,w in SAY if re.search(r,u)),'')
    no=(o.get('a') or '') if ('store' in u or t) and not(n and not u) else ''
    if not t and not no:continue
    w,j=max(fr);a,b=o['r'][j],(o['r']+o['r'][:1])[j+1];L=math.hypot(a[0]-b[0],a[1]-b[1])
    if L<2:continue
    signs.append(dict(n=no.split(';')[0].strip(),t=t,b=i,e=j,o=round(L/2,2)))
bu=unary_union(bp);papers=[Polygon(c).buffer(.2) for c in BJ['cover']];pap=unary_union(papers)
today=json.load(open(SITE+'/today.json'));wat={k:Polygon([xy(*c) for c in r]).buffer(0) for k,r in today['water'].items()}
near_=box(-1150,-1950,1500,700);fence=bu.buffer(9)
def big(g):return max(getattr(g,'geoms',[g]),key=lambda q:q.area)
def lk(*p):return[(-871.65+(1350+a/2)*1891.45/2269,-1574.66+(1640+b/2)*1891.45/2269) for a,b in p]
north=lk((90,552),(190,500),(270,462),(350,430),(440,380),(530,350),(620,320),(700,298),(780,285),(920,245),(1000,222),(1100,195),(1200,170),(1300,148),(1410,125),(1445,150),(1430,225))
south=lk((1360,262),(1290,290),(1180,312),(890,375),(780,405),(700,425),(600,445),(520,460),(440,495),(350,535),(265,585))
k=max(range(len(lake)),key=lambda i:lake[i][0]-lake[i][1]*.3 if i<25 else -1e9);kk=lake.index(at('p5',1583,803))
lake=lake[:kk+1]+north+south+lake[kk+1:]
wes=big(Polygon(lake).buffer(0)).simplify(.3)
sun=big(wat['r7320585-0'].difference(fence)).simplify(.8);deal=big(wat['361811191'].intersection(near_).difference(fence)).simplify(.8)
sea=big(wat['ocean'].buffer(-22).buffer(22).intersection(box(300,-1800,1500,330))).simplify(1.5)
# dry land: the sheets, the gaps between them, and the strip from the last sheet to today's shore
zs=np.arange(-1330,150,20.);rt=[];sh_=[]
for z in zs:
    q=pap.intersection(LineString([(-2000,z),(2000,z)])).bounds;w_=sea.intersection(LineString([(-2000,z),(2000,z)])).bounds
    if len(q)and len(w_):rt.append((q[2]-15,z));sh_.append((w_[0]+4,z))
strip=Polygon(rt+sh_[::-1]).buffer(0)
cov=big(unary_union([pap,strip,sun.buffer(12)]).buffer(45,join_style=2).buffer(-45,join_style=2)).union(LineString([blocks[2][3],blocks[2][0]]).buffer(31,cap_style=2))
cov=Polygon(big(cov).exterior)
sand=big(strip.intersection(sea.buffer(46)).difference(sea)).buffer(-.5).simplify(1)
main_=Polygon()
waters=[wes,sun,deal,sea]
print('dups',DUP,'waters',[round(w.area) for w in waters],'sand',round(sand.area),'cover',round(cov.area))
R=lambda q:[[round(x,2),round(z,2)] for x,z in list(q.exterior.coords)[:-1]]
stl=[(n,LineString(p)) for n,p in streets.lines()];old=json.load(open(__file__.rsplit('/',1)[0]+'/old_names.json'))
names=[]
for bi,b in enumerate(blocks):
    if bi<19:names.append(old[bi]);continue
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
def on(l,*p):
    s_=S[l];k_=s_.W/1300;return[s_.m(a*k_,b*k_) for a,b in p]
RAIL=on('48',(946,200),(730,1060))+on('41',(800,560),(715,900))+on('49',(735,140),(510,1040))+on('50',(740,750),(580,1340))+on('51',(800,440),(680,900),(560,1330))
BROOK=on('53',(103,722),(400,714),(570,712),(610,714),(690,692),(760,674),(865,641),(960,622),(1066,597),(1257,555))
rn=lambda q:[[round(x,2),round(z,2)] for x,z in list(q.coords)[:-1]]
ph=lambda g:[[rn(q.exterior)]+[rn(h) for h in q.interiors if Polygon(h).area>3] for q in getattr(g,'geoms',[g]) if q.geom_type=='Polygon' and q.area>3]
walk_=unary_union([p.buffer(3.6,join_style=2,mitre_limit=2) for p in bp]).intersection(cov)
lakeP=unary_union([w.buffer(.01) for w in waters])
road=unary_union([p.buffer(23,join_style=2,mitre_limit=2) for p in bp]+[LineString(RAIL).buffer(16)]).buffer(15).buffer(-15).intersection(cov).difference(walk_.buffer(-.3)).difference(lakeP.buffer(4))
loops=[rn(p.buffer(1.9,join_style=2,mitre_limit=2).exterior) for p in bp]
drive=[rn(p.buffer(7.6).simplify(.3).exterior) for p in bp]
town=dict(names=names,walk=ph(walk_.simplify(.05)),road=ph(road.simplify(.1)),yard=[ph(p.intersection(cov)) for p in bp],land=ph(cov.difference(lakeP)),loops=loops,drive=drive,origin=[LON0,LAT0],blocks=blocks,waters=[R(w) for w in waters],sand=ph(sand),rail=RAIL,brook=BROOK,cover=R(cov.simplify(.5)),hydrants=hyd,signs=signs,buildings=out,
 sheets=[dict(l=s.l,x0=round(s.x0,2),z0=round(s.z0,2),w=round(s.W*s.sx,2),h=round(s.H*s.sz,2)) for s in S.values()])
json.dump(town,open(OUT+'/town.json','w'),separators=(',',':'),ensure_ascii=False)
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
    im.resize((1500,int(1500*im.height/im.width))).save(os.path.join(tempfile.gettempdir(),f'proof{l}.jpg'),quality=85)
with Pool(3) as pool:pool.map(proof,LS)
