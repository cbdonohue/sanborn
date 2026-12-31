"""Per-sheet scans and the joined picture for the page. usage: images.py SITE_DIR OUT_DIR [YEAR]"""
import sys,json
from multiprocessing import Pool
from PIL import Image
SITE,OUT=sys.argv[1:3];YEAR=(sys.argv+['1890'])[3];PRE='' if YEAR=='1890' else YEAR+'-';T=json.load(open(OUT+'/'+PRE+'town.json'));S=sorted(T['sheets'],key=lambda s:s['l'])
def one(s):
    im=Image.open(f"{SITE}/asbury_{YEAR}_s{s['l']}/scan.webp").convert('RGBA');im=im.resize((3072,round(3072*im.height/im.width)),Image.LANCZOS)
    im.save(f"{OUT}/{PRE}sheet{s['l']}.webp",quality=62,method=4)
    k=1.5;return s,im.resize((round(s['w']*k),round(s['h']*k)),Image.LANCZOS)
if __name__=='__main__':
    with Pool(3) as p:R=p.map(one,S,chunksize=1)
    k=1.5;x0=min(s['x0'] for s in S);z0=min(s['z0'] for s in S);x1=max(s['x0']+s['w'] for s in S);z1=max(s['z0']+s['h'] for s in S)
    m=Image.new('RGB',(round((x1-x0)*k),round((z1-z0)*k)),'#f3e8cc')
    for s,im in R:m.paste(im,(round((s['x0']-x0)*k),round((s['z0']-z0)*k)),im)
    m.save(OUT+'/'+PRE+'town.webp',quality=72,method=4)
    T['mosaic']=dict(x0=round(x0,2),z0=round(z0,2),w=round(m.width/k,2),h=round(m.height/k,2));json.dump(T,open(OUT+'/'+PRE+'town.json','w'),separators=(',',':'),ensure_ascii=False);print(m.size)
