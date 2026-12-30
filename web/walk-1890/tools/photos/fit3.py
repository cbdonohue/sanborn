from tune import *
from scipy.optimize import least_squares
def G(n,img,pts,hor,g,dirv=None,y=1.75,fr=(35,85),vw=.7,fith=False,yaw0=None,b=70):
    # pts: (x,z,u[,v]) as fractions; hor: horizon row fraction; dirv: (dx,dz,u) vanishing direction
    im=cv2.imread(img);h,w=im.shape[:2];lo,hi=[math.log(w/2/math.tan(math.radians(a/2))) for a in fr[::-1]]
    def res(v):
        x,z,yw,lf,H=v;f=math.exp(lf);F=(-math.sin(yw),-math.cos(yw));R=(math.cos(yw),-math.sin(yw));e=[]
        for p in pts:
            q=(p[0]-x,p[1]-z);k=max(q[0]*F[0]+q[1]*F[1],2);e.append(w/2+f*(q[0]*R[0]+q[1]*R[1])/k-p[2]*w)
            if len(p)>3:e.append(hor*h+f*H/k-p[3]*h)
        if dirv:
            d=dirv;e.append(vw*(w/2+f*(d[0]*R[0]+d[1]*R[1])/max(d[0]*F[0]+d[1]*F[1],.05*math.hypot(d[0],d[1]))-d[2]*w))
        return e
    m=[sum(p[i] for p in pts)/len(pts) for i in(0,1)];best=None
    for dx in(-.2*b,0,.2*b):
        for dz in(-.2*b,0,.2*b):
            for a in(45,65):
                x0=[g[0]+dx,g[1]+dz];y0=math.atan2(-(m[0]-x0[0]),-(m[1]-x0[1])) if yaw0 is None else yaw0
                H=(y,3,45) if fith else (y,y-.001,y+.001)
                try:s=least_squares(res,x0+[y0,min(hi-.01,max(lo+.01,math.log(w/2/math.tan(math.radians(a/2))))),H[0]],bounds=([g[0]-b,g[1]-b,y0-1.2,lo,H[1]],[g[0]+b,g[1]+b,y0+1.2,hi,H[2]]),x_scale=[10,10,.1,.1,1],loss='soft_l1',f_scale=w*.01)
                except Exception as ex:print(ex);continue
                if best is None or s.cost<best.cost:best=s
    x,z,yw,lf,H=best.x;hf=2*math.degrees(math.atan(w/2/math.exp(lf)));print(n,'cam',round(x,1),round(z,1),'y',round(H,2),'yaw',round(yw,3),'hfov',round(hf,1),'res%',[round(100*q/w,1) for q in res(best.x)])
    return job(n,img,x,z,yw,hf,hor*h,H)
