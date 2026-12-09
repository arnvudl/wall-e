import sys
from PIL import Image, ImageChops
import numpy as np
for v in sys.argv[1:]:
    im=Image.open(f'tools/_out/f/{v}.png').convert('RGB')
    a=np.asarray(im).astype(int); m=(a.min(axis=2)<205)
    ys,xs=np.where(m); x0,x1,y0,y1=xs.min(),xs.max(),ys.min(),ys.max()
    w,h=x1-x0,y1-y0; mx=int(w*0.10); my=int(h*0.10)
    box=(max(0,x0-mx),max(0,y0-my),min(im.width,x1+mx),min(im.height,y1+my))
    c=im.crop(box)
    if c.width>1700: c=c.resize((1700,round(c.height*1700/c.width)),Image.LANCZOS)
    if v in ('eclate','s1','s6','hero'):   # pale floor shadow melts into the page white at the border; nothing else is touched
        a=np.asarray(c).astype(float); h,w=a.shape[:2]; yy,xx=np.mgrid[0:h,0:w]
        d=np.minimum(np.minimum(xx,w-1-xx)/(0.10*w),np.minimum(yy,h-1-yy)/(0.10*h)).clip(0,1); k=d*d*(3-2*d)
        lum=a.mean(axis=2,keepdims=True); pale=((lum>150)&((a.max(axis=2,keepdims=True)-a.min(axis=2,keepdims=True))<30)).astype(float)
        k=1-(1-k[...,None])*pale; a=255-(255-a)*k; c=Image.fromarray(a.clip(0,255).astype('uint8'))
    c.save(f'public/parcours/{v}.webp',quality=86,method=6)
    print(v,box,c.size)
