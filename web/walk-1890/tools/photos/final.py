# makes the photo files and photos.js
import cv2,json,re,subprocess
from fit3 import job
from PIL import Image
S='/tmp/w/site/';B='/tmp/w/ph/big/'
J={}
def A(nm,img,x,z,yaw,hf,hor,y=1.75,out=None,**k):
    g=cv2.imread(img);h,w=g.shape[:2];j=job(nm,img,x,z,yaw,hf,hor*h,y);out=out or nm+'.webp'
    im=Image.open(img).convert('RGB');im.thumbnail((1400,1400));im.save(S+out,quality=78,method=6)
    j.pop('img');j.pop('n');return dict(s=out,**j,**k)
def now(src,out,**k):
    im=Image.open('/tmp/w/ph/'+src).convert('RGB');im.thumbnail((1400,1300));im.save(S+out,quality=78,method=6);return dict(s=out,**k)
BA='George F. Bacon, Asbury Park and Ocean Grove with Their Points of Interest, 1892. Library of Congress copy. Public domain'
PE='Glimpses of New Jersey Coast Resorts, M. W. & C. Pennypacker, 1902. Library of Congress copy. Public domain'
ia=lambda b,n:f'https://archive.org/details/{b}/page/n{n}/mode/1up'
b92=lambda n:ia('asburyparkoceang00baco',n);g02=lambda n:ia('glimpsesofnewjer00asbu',n)
DP='Detroit Photographic Co., Library of Congress. No known restrictions on publication'
CC='CC BY-SA 4.0, Wikimedia Commons, made smaller here'
CW='https://commons.wikimedia.org/wiki/File:'
P=[
A('main-street-1902',B+'main02.png',-158.4,-84.5,3.023,50.0,.65,n='Main Street at Mattison',y_='1902',by=PE,u=g02(26),t='Looking south, with the railroad on the right. The mansard corner store and the row beyond it match the 1890 map.'),
A('post-office-1902',B+'post02.png',55.2,47.0,-.489,58,.86,n='The post office and Steinbach’s',y_='1902',by=PE,u=g02(27),t='The round-cornered Byram Building is on the 1890 map. Steinbach’s store is not: the wooden Commercial Hotel and shops still filled that triangle.',
  now=now('nw_Steinbachbuild.jpg','now-steinbach.webp',n='The Steinbach building in 2016',y='2016',by='Photo by Acroterion, 29 March 2016. '+CC,u=CW+'Steinbach_building_Asbury_Park_NJ1.jpg',t='Steinbach’s still stands, seen here from a little farther right than in 1902. The post office corner is out of view.')),
A('public-school-1892',B+'p14_0.png',-9.0,-216.2,-1.624,58.4,.78,n='Public school, Bond Street',y_='1892',by=BA,u=b92(14),t='The wings and the bell tower sit where the map draws them. The map says three stories, which may count the basement; the photo shows two above it.'),
A('library-1892',B+'p14_1.png',373.7,-445.5,1.705,43.6,.70,n='Library, Grand and First Avenues',y_='1892',by=BA,u=b92(14),t='The brick library is on the 1890 map with the same outline. The tower and gables are only in the photo, so the model lacks them.'),
A('kingsley-street-1902',B+'king02.png',699.8,-189.5,-.271,60.0,.283,25,n='Kingsley Street from above',y_='1902',by=PE,u=g02(17),t='Looking north over Asbury Avenue. The West End Hotel is on the left, the Coleman House on the right. The camera height is our estimate.'),
A('asbury-avenue-1892',B+'p20_0.png',871.8,-188.3,1.344,88.0,.5,2.4,n='Asbury Avenue from the boardwalk',y_='1892',by=BA,u=b92(20),t='From left: the tall Oriental House, the West End Hotel and the Coleman House. The round pavilion at far left is not on the map sheets we have.',
  now=now('now_150016199.jpg','now-boardwalk.webp',n='The boardwalk at Asbury Avenue in 2024',y='2024',by='Photo by Euthman, 24 June 2024. CC BY 4.0, Wikimedia Commons, made smaller here',u=CW+'Asbury_Park_Boardwalk_New_Jersey_2024.jpg',t='The boardwalk at Asbury Avenue, looking north along the beach rather than inland.')),
A('coleman-house-1901',B+'cole01.png',744.7,-220.7,-.687,66.9,.57,n='Coleman House',y_='1901',by=DP,u='https://www.loc.gov/item/2016808781/',t='The five-story brick wing and the older house in front of it are both on the 1890 map. The mansard roof and arcade show only in the photo.'),
A('third-avenue-1892',B+'p29_0.png',1001.6,-570.1,1.419,60.0,.648,n='Third Avenue from the beach',y_='1892',by=BA,u=b92(29),t='The Belvidere is on the right. The row of cottages on the left lines up with the map.'),
A('fourth-avenue-1892',B+'p13_0.png',999.6,-649.4,1.208,65.0,.67,n='Fourth Avenue from the beach',y_='1892',by=BA,u=b92(13),t='The Bristol is on the left and the Hotel Brunswick on the right, with a wide green between them.'),
A('hotel-brunswick-1900',B+'brun00.png',965.3,-691.8,.622,71.9,.60,n='Hotel Brunswick',y_='1900',by=DP,u='https://www.loc.gov/item/2016808780/',t='The hotel’s long front matches the 1890 map. We do not find the low hall on the right there, so it was probably added later.',
  now=now('nw_WonderBarNJ1jp.jpg','now-wonder-bar.webp',n='The Wonder Bar in 2016',y='2016',by='Photo by Acroterion, 29 March 2016. '+CC,u=CW+'Wonder_Bar_NJ1.jpg',t='The hotel is gone. The Wonder Bar stands on the same block, nearer Fifth Avenue.')),
A('lafayette-1905',B+'four05.png',656.7,-770.2,-1.219,84.4,.76,n='The Lafayette, Fourth Avenue',y_='about 1905',by='Detroit Publishing Co., Library of Congress. No known restrictions on publication',u='https://www.loc.gov/item/2016811662/',t='The 1890 map names The Lafayette here, four stories with a porch along the front. Farther down are the Berwin, Sunset Hall and the Brunswick.',
  now=now('nw_AsburyLanesNJ1.jpg','now-asbury-lanes.webp',n='Asbury Lanes in 2016',y='2016',by='Photo by Acroterion, 7 July 2016. '+CC,u=CW+'Asbury_Lanes_NJ1.jpg',t='One block toward the sea on Fourth Avenue. Asbury Lanes stands about where Sunset Hall was.')),
A('seventh-avenue-1892',B+'p17_0.png',1037.9,-1191.6,1.325,60.0,.63,n='Seventh Avenue from the beach',y_='1892',by=BA,u=b92(17),t='East End Villa is on the left and Sea Breeze Villa on the right, both three stories on the 1890 map.'),
]
old=json.load(open('/tmp/w/ph/old2.json'))
for o,n,pg,t in((0,'Cookman Avenue from Main',11,'Steinbach’s store is on the right. Its tower and corner come from this photo; the footprints come from the map.'),(1,'Mattison Avenue from Main',23,'The bank and the post office are on the left. The store at 228 Main Street is on the right.')):
    q=old[o];P.insert(o,dict(s=q['s'],c=q['c'],yaw=q['yaw'],fov=47,rise=q['rise'],ar=round(889/545,4),n=n,y_='1892',by=BA,u=b92(pg),t=t))
for p in P:p['y']=p.pop('y_')
open(S+'photos.js','w').write('/* The old photographs: where each was taken, what it shows, and its credit. now = a present-day photo that may be reused. */\nwindow.PHOTOS = [\n'+',\n'.join('  '+json.dumps(p,ensure_ascii=False) for p in P)+'\n];\n')
print(len(P));subprocess.run('ls -la /tmp/w/site/*18*.webp /tmp/w/site/*19*.webp /tmp/w/site/now*',shell=True)
