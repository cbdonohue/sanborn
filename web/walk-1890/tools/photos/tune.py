# fit -> render -> stack photo over model with a shared grid
import json,math,sys,subprocess,cv2,numpy as np
def job(n,img,x,z,yaw,hf,hor,y=1.75):
    g=cv2.imread(img);h,w=g.shape[:2];ar=w/h;f=w/2/math.tan(math.radians(hf/2))
    return dict(n=n,c=[round(x,2),round(z,2),y],yaw=round(yaw,4),fov=round(2*math.degrees(math.atan(h/2/f)),2),rise=round(hor/h-.5,3),ar=round(ar,4),img=img)
def run(J,out,W=950,cols=1):
    json.dump(J,open('/tmp/w/ph/jobs.json','w'));print(subprocess.run(['node','/tmp/w/tune.js','/tmp/w/ph/jobs.json'],capture_output=True,text=True))
    R=[]
    for j in J:
        a=cv2.imread(j['img']);b=cv2.imread(f"/tmp/w/ph/t_{j['n']}.png");H=round(W/j['ar'])
        o=[]
        for i in(a,b):
            i=cv2.resize(i,(W,H))
            for k in range(0,W,W//10):cv2.line(i,(k,0),(k,H),(0,0,255),1)
            o.append(i)
        c=np.vstack([o[0],o[1]]);cv2.putText(c,j['n'],(5,24),0,.8,(0,0,255),2);R.append(c)
    rows=[]
    for i in range(0,len(R),cols):
        r=R[i:i+cols];m=max(q.shape[0] for q in r);r=[cv2.copyMakeBorder(q,0,m-q.shape[0]+6,0,6,0) for q in r]
        while len(r)<cols:r.append(np.zeros_like(r[0]))
        rows.append(np.hstack(r))
    cv2.imwrite(out,np.vstack(rows))
