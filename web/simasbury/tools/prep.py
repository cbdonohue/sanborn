# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "shapely"]
# ///
"""Remake ../buildings.json from source/. Give the original scan as an argument to remake ../sheet.webp too."""
import json,math,sys
from pathlib import Path
from PIL import Image,ImageDraw
Image.MAX_IMAGE_PIXELS=None
from shapely.geometry import Polygon,shape
from shapely.ops import transform
out=str(Path(__file__).resolve().parents[1])+'/';r=str(Path(__file__).resolve().parent/'source')+'/'
d=json.load(open(r+'asbury_1890_s35.geojson'));t=json.load(open(r+'placement.json'))
W,H=t['size'];(s,w),(n,e)=t['sheet'];a,b,c,dd,ee,f=t['toImage']
def merc(y):return math.log(math.tan(math.pi/4+math.radians(y)/2))
def inv(lon,lat):
  X=(lon-w)/(e-w)*W;Y=(merc(n)-merc(lat))/(merc(n)-merc(s))*H
  D=a*ee-b*dd;X-=c;Y-=f
  return ((ee*X-b*Y)/D/8,(-dd*X+a*Y)/D/8)
P=[];rows=[];worst=0
for x in d['features']:
  p=x['properties'];g=shape(x['geometry']);g=transform(lambda X,Y,z=None:tuple(zip(*[inv(i,j) for i,j in zip(X,Y)])) ,g)
  if g.geom_type!='Polygon':g=max(g.geoms,key=lambda q:q.area)
  B=[v*8 for v in g.bounds];worst=max(worst,*[abs(q-p[k]) for q,k in zip(B,('px_left','px_top','px_right','px_bottom'))])
  g=g.buffer(0);g=g if g.geom_type=='Polygon' else max(g.geoms,key=lambda q:q.area)
  P.append(g);c0=g.representative_point()
  rows.append(dict(id=int(p['id'][-4:]),m={'frame':0,'brick':1,'frame_special':2}[p['material']],s=p['stories'],u=p['use'],n=p['name'],a=p['address'],ar=round(g.area),c=[round(c0.x,1),round(c0.y,1)],g=[round(v,1) for q in g.exterior.coords[:-1] for v in q]))
print('px check worst',worst)
k=0
for i,q in enumerate(P):
  N=[]
  for j,z in enumerate(P):
    if i!=j:
      D=q.distance(z)
      if D<50:N.append([j,round(D,1)]);k+=1
  rows[i]['nb']=N
print('links',k,'avg',k/len(P),'areas',sorted(x['ar'] for x in rows)[::40])
N0=inv(-74.011,40.216);N1=inv(-74.011,40.217);print('north',N1[0]-N0[0],N1[1]-N0[1])
open(out+'buildings.json','w').write('[\n'+',\n'.join(json.dumps(x,separators=(',',':')) for x in rows)+'\n]\n')
if len(sys.argv)>1:
  im=Image.open(sys.argv[1]).convert('RGB');z=im.resize((2720,round(2720*im.height/im.width)),Image.LANCZOS);z.save(out+'sheet.webp',quality=66,method=6);print(z.size,im.size)
