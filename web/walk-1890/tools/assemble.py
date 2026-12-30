"""Join the traced blocks of all sheets into one town-wide set -> /tmp/w/blocks.json"""
import json,math,re,sys
from shapely.geometry import Polygon,Point,shape
from shapely.ops import unary_union
from shapely.strtree import STRtree
LON0,LAT0=-74.0112,40.2163;KX=111320*math.cos(math.radians(LAT0));KY=111050
M={m['label']:m for m in json.load(open('/tmp/w/bm/sheets.json')) if 'key' in m}
A=json.load(open('/tmp/w/auto.json'));R=json.load(open('/tmp/w/comps.json'));paper={l:Polygon(d['paper']).buffer(0) for l,_,d in R}
def T(l):
    (so,w),(n,e)=M[l]['bounds'];s=(e-w)*KX/1300;x0,z0=(w-LON0)*KX,-(n-LAT0)*KY
    return lambda q:[(x0+a*s,z0+b*s) for a,b in q]
# hand-read corners, in pixels of a 1300-wide picture of the sheet
H={'49':[[(120,698),(464,796),(405,1011),(62,912)],[(743,202),(953,257),(887,505),(676,452)],[(660,515),(870,570),(803,821),(594,765)],[(585,830),(788,883),(733,1085),(525,1030)]],
'50':[[(416,27),(803,132),(722,428),(333,322)],[(918,274),(1137,334),(1084,525),(867,465)],[(848,537),(1066,597),(1013,786),(796,727)],[(242,655),(704,780),(650,972),(189,845)],[(503,1007),(630,1042),(577,1231),(452,1197)]],
'51':[[(386,113),(670,190),(620,379),(335,299)],[(696,198),(814,229),(761,417),(645,386)],[(315,372),(765,501),(741,590),(660,885),(560,900),(490,912),(522,745),(510,680),(466,614),(264,560)],[(244,627),(440,680),(480,700),(493,750),(487,830),(470,915),(283,943),(207,769)],
 [(812,515),(1034,575),(960,848),(790,873)],[(712,930),(960,895),(890,1150),(660,1222),(667,1095)],[(382,981),(618,945),(632,990),(545,1320),(394,1287)],[(60,971),(260,995),(303,990),(352,1103),(359,1240),(350,1278),(0,1185)]],
'53':[[(162,95),(792,157),(780,300),(148,240)],[(145,277),(258,289),(221,716),(106,716)],[(284,291),(776,338),(763,482),(270,433)],[(265,472),(761,518),(750,672),(610,712),(244,713)],[(832,160),(1291,206),(1257,548),(1066,596),(762,671),(790,341),(816,341)],[(103,727),(610,718),(1257,562),(1231,826),(125,838)],[(135,885),(1227,873),(1205,1095),(1160,1092),(1020,1095),(155,1005)],[(85,88),(116,92),(100,235),(74,232)],[(70,269),(97,271),(56,712),(74,838),(15,840)]],
'54':[[(106,67),(156,73),(75,975),(3,968)],[(206,77),(475,111),(463,225),(731,880),(711,1053),(428,1019),(442,882),(185,248)],[(522,117),(790,149),(1173,1108),(759,1059),(777,878),(776,868),(511,217)],[(965,458),(1202,532),(1111,823)]],
'55':[[(60,663),(450,688),(550,930),(150,906),(3,866)],[(158,306),(300,315),(424,621),(75,598)],[(205,140),(238,158),(281,270),(167,263)],[(652,741),(1101,862),(1054,1031),(604,909)],[(782,277),(1232,399),(1183,569),(735,447)]],
'41':[[(929,259),(1145,319),(1072,600),(855,540)],[(735,1008),(949,1068),(877,1347),(663,1287)],[(95,828),(172,851),(98,1129),(24,1108)]],
'39':[[(676,256),(926,326),(634,412)]],'45':[[(170,874),(548,978),(492,1212),(102,1142)]],'47':[[(260,290),(486,294),(438,428),(228,372)]],'42':[[(858,1050),(1014,1096),(946,1386),(786,1343)]],'40':[[(902,988),(1040,1030),(1020,1085),(876,1100)]]}
DROP={'39':[3],'41':[1],'43':[5],'47':[3],'49':[3,4,5,8],'50':[0,1,2,5,6,7],'51':'all','53':'all','54':[1,2,4],'55':[0,2,8],'35':'all','36':'all'}
if __name__=='__main__':
    old=json.load(open('/tmp/w/site/town.json'))['blocks'] if len(sys.argv)<2 else json.load(open(sys.argv[1]))
    json.dump(old[:19],open('/tmp/w/old_blocks.json','w'))
    base=[Polygon(b).buffer(0) for b in old[:19]];bu=unary_union(base)
    whole=[];cut=[]
    def add(p,l):
        p=p.buffer(0);h=p.convex_hull
        if h.area/p.area<1.12 and l!='54' and not(l=='47' and p.area>15000):p=h
        o=p.intersection(bu).area/p.area
        if o>.15:return
        edge=p.exterior.intersection(paper[l].exterior.buffer(2.5)).length
        (cut if edge>8 else whole).append((p,l))
    for l in M:
        d=DROP.get(l,[])
        if d!='all':
            for i,r in enumerate(A[l]):
                if i not in d:add(Polygon(r),l)
        for r in H.get(l,[]):add(Polygon(T(l)(r)),l)
    acc=[]
    for p,l in sorted(whole,key=lambda t:-t[0].area):
        if any(p.intersection(q).area>.15*min(p.area,q.area) for q in acc):print('dup whole',l,round(p.area));continue
        acc.append(p)
    wu=unary_union(acc+base)
    left=[]
    for p,l in cut:
        if p.intersection(wu).area>.15*p.area:continue
        left.append(p.difference(wu.buffer(6,join_style=2)))
    m=unary_union(left).buffer(3.2,join_style=2).buffer(-3.2,join_style=2)
    b2=[]
    for json_l in M:
        for f in json.load(open(f"/tmp/w/bm/{M[json_l]['key']}/buildings.json"))['features']:
            b2.append(Polygon([((a-LON0)*KX,-(b-LAT0)*KY) for a,b in f['geometry']['coordinates'][0]]).representative_point())
    tr=STRtree(b2);cuts=[]
    for q in getattr(m,'geoms',[m]):
        n=len(tr.query(q,predicate='contains'));w=2*q.area/q.length
        if q.area<150 or(n==0 and w<9 ):continue
        q=Polygon(q.exterior);h=q.convex_hull;q=h if h.area/q.area<1.1 else q;cuts.append(q)
    new=[q.simplify(1.0) for q in acc+cuts]
    new=[q for q in new if q.area>150]
    al=base+new;blocks=[list(b) for b in old[:19]]+[[(round(x,2),round(z,2)) for x,z in q.exterior.coords[:-1]] for q in new]
    u=unary_union([q.buffer(4) for q in al]);out=[p for p in b2 if not u.contains(p)]
    ov=[(i,j) for i in range(len(al)) for j in range(i) if al[i].intersection(al[j]).area>5]
    print(len(blocks),'blocks',len(out),'buildings outside any block; overlaps',ov)
    json.dump(dict(blocks=blocks,cover=[list(p.exterior.coords) for p in paper.values()]),open('/tmp/w/blocks.json','w'))
    from PIL import Image,ImageDraw
    im=Image.open('/tmp/w/mosaic.jpg').convert('RGB');xs=[p.bounds for p in paper.values()];x0=min(b[0] for b in xs);z0=min(b[1] for b in xs);x1=max(b[2] for b in xs);z1=max(b[3] for b in xs);print('bounds',x0,z0,x1,z1,im.size)
    k=im.width/(x1-x0);d=ImageDraw.Draw(im);f=lambda q:[((x-x0)*k,(z-z0)*k) for x,z in q]
    td=json.load(open('/tmp/w/bm/today.json'));
    for w in list(td['water'].values())+list(td['beach'].values()):
        g=w.get('g',w.get('rings',w)) if isinstance(w,dict) else w
        for r in ([g] if isinstance(g[0][0],(int,float)) else g):d.line(f([((a-LON0)*KX,-(b-LAT0)*KY) for a,b in r]),fill=(0,170,200),width=3)
    for i,b in enumerate(blocks):
        d.line(f(b+b[:1]),fill=(0,60,220) if i<19+len(acc) else (0,150,60),width=4);c=Polygon(b).representative_point();d.text(f([(c.x,c.y)])[0],str(i),fill=(220,0,0),font_size=30)
    for p in out:x,z=f([(p.x,p.y)])[0];d.ellipse([x-6,z-6,x+6,z+6],outline=(255,0,0),width=3)
    im.save('/tmp/w/proofall.png')
    im.crop((0,0,2269,1240)).save('/tmp/w/pa1.jpg',quality=85);im.crop((0,1225,2269,2465)).save('/tmp/w/pa2.jpg',quality=85)
