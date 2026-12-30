import json,math,cv2,numpy as np
from shapely.geometry import Polygon,LineString,shape
from shapely.ops import unary_union
R=json.load(open('/tmp/w/comps.json'));sheets={}
for l,th,d in R:sheets.setdefault(l,dict(paper=d['paper'],p=[]))['p'].append(d['comps'])
out={}
for l,s in sheets.items():
    pap=Polygon(s['paper']);acc=[]
    for comps in s['p']:
        c=[Polygon(o['r']).buffer(0) for o in comps if o['r'] and o['a']>250 and o['a']<.6*pap.area and o['str']/math.sqrt(o['a'])<=1.0]
        acc.append(unary_union([q for q in c if q.area/q.length>2]).buffer(.8,join_style=2).buffer(-.8,join_style=2))
    u=unary_union(acc).buffer(.6,join_style=2).buffer(-.6,join_style=2)
    out[l]=[Polygon(q.exterior).simplify(.9) for q in getattr(u,'geoms',[u]) if q.area>400]
json.dump({l:[[list(p) for p in q.exterior.coords[:-1]] for q in v] for l,v in out.items()},open('/tmp/w/auto.json','w'))
import sys
M=[m for m in json.load(open('/tmp/w/bm/sheets.json')) if 'key' in m]
LON0,LAT0=-74.0112,40.2163;KX=111320*math.cos(math.radians(LAT0));KY=111050
for m in M:
    l=m['label'];(so,w),(n,e)=m['bounds'];im=cv2.imread(f"/tmp/w/bm/{m['key']}/scan.webp",cv2.IMREAD_UNCHANGED)[:,:,:3];H,W=im.shape[:2];k=1300/W
    v=cv2.resize(im,(1300,int(H*k)),interpolation=cv2.INTER_AREA);x0,z0=(w-LON0)*KX,-(n-LAT0)*KY;sx=(e-w)*KX/1300;sz=(n-so)*KY/v.shape[0]
    for i,q in enumerate(out[l]):
        cv2.polylines(v,[np.array([[(a-x0)/sx,(b-z0)/sz] for a,b in q.exterior.coords],int)],True,(200,60,0),3);r=q.representative_point();cv2.putText(v,str(i),(int((r.x-x0)/sx)-10,int((r.y-z0)/sz)),0,1,(0,0,220),3)
    cv2.imwrite(f'/tmp/w/au{l}.jpg',v)
print({l:len(v) for l,v in out.items()})
