"""iPhone 17 Pro with a real screen inside. Sizes in Apple's points."""
import numpy as np,json
from functools import lru_cache
from PIL import Image,ImageDraw
import real
K=2; W,H=1080,1920; PX0,PT,PW=70,640,940; U=PW/434          # 71.9 mm body, 66.6 mm screen: the screen sits 16 pt inside
def sq(x0,y0,x1,y1,r,n=2.45):
    P=[]; k=2/n
    for cx,cy,a in((x1-r,y1-r,0),(x0+r,y1-r,90),(x0+r,y0+r,180),(x1-r,y0+r,270)):
        for q in np.radians(np.linspace(a,a+90,60)): c,z=np.cos(q),np.sin(q); P.append(((cx+r*np.sign(c)*abs(c)**k)*K,(cy+r*np.sign(z)*abs(z)**k)*K))
    return P
def mask(pts): m=Image.new('L',(W*K,H*K),0); ImageDraw.Draw(m).polygon(pts,fill=255); return m
def metal(stops): x=np.linspace(0,1,W*K); c=np.stack([np.interp(x,[s[0] for s in stops],[s[1][i] for s in stops]) for i in range(3)],-1)[None]; return Image.fromarray(np.broadcast_to(c,(H*K,W*K,3)).astype(np.uint8)).convert('RGBA')
@lru_cache(None)
def body():
    im=Image.new('RGBA',(W*K,H*K),(0,0,0,0)); d=ImageDraw.Draw(im); b,e,B=PX0,PX0+PW,PT+910*U; T=(186,184,184),(245,244,243),(150,148,149); f=lambda x:x/W
    for y,h,left in((160,34,1),(221,64,1),(300,64,1),(262,102,0)): d.rounded_rectangle([v*K for v in((b-5,PT+y*U,b+10,PT+(y+h)*U) if left else (e-10,PT+y*U,e+5,PT+(y+h)*U))],4*K,fill=(158,157,160,255))
    im.paste(metal([(f(b),T[2]),(f(b+5),T[1]),(f(b+14),T[0]),(.5,(214,213,213)),(f(e-14),T[0]),(f(e-5),T[1]),(f(e),T[2])]),(0,0),mask(sq(b,PT,e,B,78*U)))
    for i,c in((6.2*U,(112,111,113,255)),(7*U,(8,8,10,255))): im.paste(c,(0,0),mask(sq(b+i,PT+i,e-i,B-i,78*U-i)))
    return im
@lru_cache(None)
def shape():                                      # Apple's own screen outline
    w=round(402*U*K); return Image.open('mask.png').convert('RGBA').getchannel('A').resize((w,round(w*2622/1206)),Image.LANCZOS)
def draw(js,active,k):
    J=json.loads(js); s=real.screen(J['real'],J['message'],J.get('first',1),active,k); m=shape(); im=body().copy(); im.paste(s.resize(m.size,Image.LANCZOS),(round((PX0+16*U)*K),round((PT+16*U)*K)),m); return im.resize((W,H),Image.LANCZOS)
