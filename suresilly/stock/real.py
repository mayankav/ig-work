"""Real photos of Apple's Messages app. Changed: the sample sender number, the red highlight, the camera cut-out put back (island.png, from Apple's own screenshot tool), and the plain person icon (avatar.png, from our own capture) where newer iOS shows made-up initials."""
import numpy as np,re
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFilter
RED=np.array([228,40,34.])
def boxes(ink,x0,y0):                             # words as boxes, in reading order: blank rows split lines, wide gaps split words
    out=[]; r=ink.any(1); e=np.flatnonzero(np.diff(np.r_[0,r,0]))
    L=[]
    for a,b in zip(e[::2],e[1::2]):
        if L and a-L[-1][1]<4: L[-1][1]=b
        else: L.append([a,b])
    for a,b in L:
        if b-a<14: continue
        c=np.flatnonzero(ink[a:b].any(0)); g=np.flatnonzero(np.diff(c)>11); s=np.r_[c[0],c[g+1]]; t=np.r_[c[g],c[-1]]; out+=[(x0+p,y0+a,x0+q+1,y0+b) for p,q in zip(s,t)]
    return out
@lru_cache(None)
def load(name,message,number='nn.png'):           # message uses [[...]] around each sign
    a=np.asarray(Image.open(name).convert('RGB')).astype(float); a[30:160,380:830]*=1-np.asarray(Image.open('island.png'))[...,3:]/255; a[180:352,500:706]=np.asarray(Image.open('avatar.png')); n=np.asarray(Image.open(number))[...,3]/255; y,x=np.where(n>.5); n=n[y.min()-2:y.max()+3,x.min()-2:x.max()+3]; h,w=n.shape
    a[376:432,350:832]=a[376:432,346:347]; X=591-w//2; Y=378; a[Y:Y+h,X:X+w]*=(1-n[...,None]); num=(X+2,Y+2,X+w-2,Y+h-2)
    bub=(abs(a-[233,233,235]).sum(-1)<8); rows=np.flatnonzero(bub[600:1700,60:200].sum(1)>60)+600; end=rows[np.flatnonzero(np.diff(np.r_[rows,9999])>25)[0]]+1
    top=rows[0]; W=boxes(a[top:end,66:900].mean(-1)<120,66,top); T=re.findall(r'\[\[|\]\]|[^\s\[\]]+',message); sg=0; k=0; S={}; i=0
    for t in T:
        if t=='[[': k+=1; sg=k
        elif t==']]': sg=0
        else:
            if sg: S.setdefault(sg,[]).append(W[i])
            i+=1
    assert i==len(W),(name,i,len(W)); return a,S,num
def screen(name,message,first,act,k):             # act: which sign is lit (0 = none); first=2 when sign 1 is the sender
    a,S,num=load(name,message)
    if not act: return Image.fromarray(a.round().astype(np.uint8))
    B=[num] if act<first else S[act-first+1]; m=np.zeros(a.shape[:2]); L={}
    for x0,y0,x1,y1 in B: L.setdefault(next((q for q in L if abs(q-y1)<20),y1),[]).append((x0,y0,x1,y1))
    for q in L: m[min(b[1] for b in L[q])-6:q+3,L[q][0][0]-7:L[q][-1][2]+7]=1
    m=np.asarray(Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(float)/255
    bg=np.array([254,254,254.]) if act<first else np.array([233,233,235.]); ink=np.clip(1-a.mean(-1)/bg.mean(),0,1)[...,None]; m=m[...,None]
    dim=a+(255-a)*.62*k; dim[:178]=a[:178]        # the clock row stays crisp
    o=dim*(1-m)+((bg+(255-bg)*.62*k)*(1-ink)+RED*k*ink)*m; im=Image.fromarray(o.clip(0,255).round().astype(np.uint8)); d=ImageDraw.Draw(im); tot=sum(v[-1][2]-v[0][0] for v in L.values())*k
    for q in sorted(L):
        x0,x1=L[q][0][0],L[q][-1][2]
        if tot>4: d.rounded_rectangle([x0,q+1,min(x1,x0+tot),q+6],2,fill=tuple(int(v) for v in RED))
        tot-=x1-x0
    return im
