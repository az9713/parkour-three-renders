# contact sheet of every 14th frame of a film, plus frame-to-frame jumps compared with the C++ film
import cv2,sys,numpy as np
a,b,out=sys.argv[1:4]; A,B=cv2.VideoCapture(a),cv2.VideoCapture(b); th=[];da=[];db=[];diff=[];pa=pb=None;i=0
while True:
    x,f=A.read();y,g=B.read()
    if not x or not y: break
    if i%14==0: th.append(cv2.resize(f,(320,180),interpolation=cv2.INTER_AREA))
    f=cv2.resize(f,(480,270),interpolation=cv2.INTER_AREA).astype(int);g=cv2.resize(g,(480,270),interpolation=cv2.INTER_AREA).astype(int)
    diff.append(abs(f-g).mean())
    if i: da.append(abs(f-pa).mean());db.append(abs(g-pb).mean())
    pa,pb=f,g;i+=1
while len(th)%6: th.append(th[0]*0)
cv2.imwrite(out,np.vstack([np.hstack(th[k:k+6]) for k in range(0,len(th),6)]))
d=np.array(diff);print(i,'frames; mean abs difference %.1f, worst %.1f at %d'%(d.mean(),d.max(),d.argmax()),{n:round(d[p:q].mean(),1) for n,p,q in (('atrium',0,107),('descent',107,257),('crossing',257,335),('return',335,465),('stage',465,554))})
j=np.array(da)-np.array(db);print('largest extra frame-to-frame change:',[(int(k)+1,round(float(da[k]),1),round(float(db[k]),1)) for k in np.argsort(-j)[:8]])
