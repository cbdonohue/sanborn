"""Find city blocks on every scan: areas closed off by solid ink (or the paper's edge). Writes comps.json and a proof picture per sheet."""
import json,math,sys,cv2,numpy as np
from multiprocessing import Pool
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
BM='/tmp/w/bm';LON0,LAT0=-74.0112,40.2163;KX=111320*math.cos(math.radians(LAT0));KY=111050
xy=lambda lon,lat:((lon-LON0)*KX,-(lat-LAT0)*KY)
today=json.load(open(BM+'/today.json'))
ST=[LineString([xy(*c) for c in t['g']]) for t in today['streets'].values() if t['n'] and len(t['g'])>1 and 'Boardwalk' not in t['n']]
def one(a):
    m,TH,KN=a
    (so,w),(n,e)=m['bounds'];im=cv2.imread(f"{BM}/{m['key']}/scan.webp",cv2.IMREAD_UNCHANGED);H,W=im.shape[:2]
    x0,z0=xy(w,n);x1,z1=xy(e,so);sx=(x1-x0)/W;sz=(z1-z0)/H
    al=im[:,:,3]>128;g=im[:,:,:3].astype(int).sum(2)/3;al2=cv2.erode(al.astype(np.uint8),np.ones((9,9)))
    ink=((g<TH)&al).astype(np.uint8);ink=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((KN,KN)))
    free=((ink==0)&(al2>0)).astype(np.uint8);k,lab,st,_=cv2.connectedComponentsWithStats(free,connectivity=4)
    paper=max(cv2.findContours(al.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],key=cv2.contourArea)[:,0,:]
    PP=Polygon(paper).simplify(12);px=1/abs(sx);edge=PP.buffer(-14).exterior;out=[]
    toW=lambda c:[(x0+x*sx,z0+y*sz) for x,y in c]
    for i in range(1,k):
        a=st[i,4]*abs(sx*sz)
        if a<150:continue
        x,y,ww,hh=st[i,:4];M=(lab[y:y+hh,x:x+ww]==i).astype(np.uint8);M=cv2.copyMakeBorder(M,2,2,2,2,cv2.BORDER_CONSTANT)
        c=max(cv2.findContours(M,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],key=cv2.contourArea)[:,0,:]+[x-2,y-2]
        P=Polygon(c)
        if not P.is_valid:P=P.buffer(0)
        if P.geom_type!='Polygon':P=max(P.geoms,key=lambda q:q.area)
        P=P.simplify(2);PW=Polygon(toW(P.exterior.coords)).buffer(0)
        fill=PW.area;solid=st[i,4]*abs(sx*sz)
        s=sum(PW.intersection(l).length for l in ST if l.intersects(PW))
        cut=P.intersection(edge.buffer(8)).area>0 and P.exterior.intersection(edge.buffer(12)).length/px
        out.append(dict(i=len(out),a=round(fill),solid=round(solid),str=round(s),cut=round(float(cut),1),wid=round(PW.area/max(PW.length/2,1),1),r=[[round(q,2) for q in p] for p in PW.exterior.coords[:-1]] if PW.geom_type=='Polygon' else []))
    pap=[[round(q,2) for q in p] for p in toW(PP.exterior.coords[:-1])]
    return m['label'],TH,dict(paper=pap,comps=out)
if __name__=='__main__':
    M=[m for m in json.load(open(BM+'/sheets.json')) if 'key' in m]
    J=[(m,t,k) for m in M for t,k in((150,3),(185,3),(185,7),(200,13))]
    with Pool(4) as p:R=p.map(one,J,chunksize=1)
    json.dump(R,open('/tmp/w/comps.json','w'))
