from PIL import Image
import numpy as np,glob,os,json
fs=sorted(glob.glob('tools/_out/seq2/f??.png')); N=len(fs)
x0=y0=10**9;x1=y1=0
for f in fs:
    a=np.asarray(Image.open(f).convert('RGB')).astype(int); ys,xs=np.where(a.min(axis=2)<240)
    x0=min(x0,xs.min());x1=max(x1,xs.max());y0=min(y0,ys.min());y1=max(y1,ys.max())
m=36; W0,H0=Image.open(fs[0]).size
box=(max(0,int(x0)-m),max(0,int(y0)-m),min(W0,int(x1)+m),min(H0,int(y1)+m)); cw,ch=box[2]-box[0],box[3]-box[1]; print(box,cw,ch)
os.makedirs('public/parcours/tete',exist_ok=True)
for o in glob.glob('public/parcours/tete/*'): os.remove(o)
tot=0; A=[]
for i,f in enumerate(fs):
    c=Image.open(f).convert('RGB').crop(box)
    p=f'public/parcours/tete/f{i:02d}.webp'; c.save(p,quality=78,method=6); tot+=os.path.getsize(p)
    c.resize((cw//2,ch//2),Image.LANCZOS).save(f'public/parcours/tete/s{i:02d}.webp',quality=70,method=6)
    j=json.load(open(f+'.json')); A.append({k:[round((v[0]*W0-box[0])/cw,4),round((v[1]*H0-box[1])/ch,4)] for k,v in j.items()})
json.dump(A,open('public/parcours/tete/a.json','w'),separators=(',',':'))
print(N,cw,ch,tot/1e6,'MB')
import re
s=open('index.html',encoding='utf8').read()
s=re.sub(r'(<canvas width=")\d+(" height=")\d+',rf'\g<1>{cw}\g<2>{ch}',s)
s=re.sub(r'(tete/f\d\d.webp" width=")\d+(" height=")\d+',rf'\g<1>{cw}\g<2>{ch}',s)
open('index.html','w',encoding='utf8').write(s)
