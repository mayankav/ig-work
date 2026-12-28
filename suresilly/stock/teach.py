"""Reel with a teaching part. python teach.py spec.json out.mp4 [preview seconds...]
hook 0-2.9 | message card 2.9-12.5 (three signs, one at a time) | melt, rule, send"""
import sys,json,subprocess,re,numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from type import font
from scipy.ndimage import uniform_filter1d
from cut import words
J=json.load(open(sys.argv[1])); FPS=30; HOLD=9.7; CUT=2.87; N=round((10+HOLD)*FPS); INK=(29,29,31); RED=(226,42,36)
eo=lambda u:1-(1-min(1,max(0,u)))**3
io=lambda u:(lambda u:u*u*u*(u*(6*u-15)+10))(min(1,max(0,u)))
from phone import draw
JS=json.dumps(J)
T0=2.95; SG=[6.3,8.25,10.2]; OUT=12.15
fit=lambda t,z:min(z,int(z*960/max(font(z,600).getlength(l)*.93 for l in t.split('\n'))))   # long lines get smaller, never cut
HEAD=[(words(J['hook'],fit(J['hook'],112),430),None,2.75),(words(J.get('title','3 signs\nit’s fake'),112,400),3.15,6.05)]
HEAD+=[(words(f'{i+1}\n{s}',fit(s,104),400),SG[i]+.02,(SG+[OUT])[i+1]-.22) for i,s in enumerate(J['signs'])]
HEAD+=[(words(J.get('label','Example'),30,596,500,(110,110,115)),3.6,OUT-.1)]
HEAD+=[(words(J['rule'],J.get('rule_size',92),385),4.55+HOLD,7.0+HOLD),(words(J['close'],112,430),7.35+HOLD,None),(words(J['source'],30,1500,500,(110,110,115)),4.8+HOLD,None)]
def base(f):
    a=np.asarray(Image.open(f"{J['frames']}/{f:04d}.png").convert('RGB').resize((1080,1920),Image.LANCZOS)).astype(np.float32)/255; a=np.clip(a/.957,0,1); return np.where(a>.9,.9+(a-.9)*.95,a)
def rise(t): return (1-(1-min(1,max(0,(t-T0)/1.05)))**4)*io(min(1,(t-T0)/.12+.5))*(1-io((t-OUT)/.6)) if t>T0 else 0.
def frame(i):
    t=i/FPS; f=round(min(t,CUT)*FPS) if t<CUT+HOLD else min(299,round((t-HOLD)*FPS)); a=base(f); p=rise(t)
    if T0<t<OUT+.6:
        bl=Image.fromarray((a*255).astype(np.uint8)); z=1+.05*p; bl=bl.resize((round(1080*z),round(1920*z)),Image.BICUBIC); ox,oy=(bl.width-1080)//2,(bl.height-1920)//2+round(6*np.sin(t*1.2)*p); bl=bl.crop((ox,oy,ox+1080,oy+1920)); soft=np.asarray(bl.filter(ImageFilter.GaussianBlur(.1+13*p))).astype(np.float32)/255
        act=sum(t>=x for x in SG); st=SG[act-1] if act else 0; k=eo((t-st)/.55) if act else 0; ph=draw(JS,act,round(k,3)); sc=1+.018*io((t-T0)/9); dy=(1-p)*1330
        q=ph.transform(ph.size,Image.AFFINE,(1/sc,0,540-540/sc,0,1/sc,(640-640/sc)-dy/sc),Image.BICUBIC); q=np.asarray(q).astype(np.float32)/255; q[...,:3]*=q[...,3:]; v=(rise(t-.5/FPS)-rise(t+.5/FPS))*1330*.55
        if abs(v)>2:                              # half-shutter motion blur along the phone's path
            q=uniform_filter1d(q,max(2,round(abs(v))),axis=0,mode='nearest')
        al=q[...,3]; sh=np.asarray(Image.fromarray((al*255).astype(np.uint8)).resize((270,480)).filter(ImageFilter.GaussianBlur(15)).resize((1080,1920),Image.BICUBIC)).astype(np.float32)/255; sh=np.concatenate([np.zeros((26,1080),np.float32),sh[:-26]])
        a=soft*(1-.20*sh[...,None]*np.array([.95,.95,.7])); a=a*(1-al[...,None])+q[...,:3]
    im=Image.fromarray((a*255+np.random.default_rng(i).uniform(-.6,.6,a.shape)+.5).clip(0,255).astype(np.uint8)).convert('RGBA')
    for L,x,y in HEAD:
        k=1. if x is None else eo((t-x)/.5); o=1. if y is None else 1-eo((t-y)/.22)
        if t<(x or 0) or o<=0: continue
        q=L
        if k<1: q=q.filter(ImageFilter.GaussianBlur((1-k)*9)); q=q.transform(q.size,Image.AFFINE,(1,0,0,0,1,-(1-k)*22))
        if o<1: q=q.filter(ImageFilter.GaussianBlur((1-o)*7))
        al=np.asarray(q)[...,3].astype(np.float32)*k*o; q=q.copy(); q.putalpha(Image.fromarray(al.astype(np.uint8))); im=Image.alpha_composite(im,q)
    return im.convert('RGB')
if __name__=='__main__':
    if len(sys.argv)>3:
        P=[round(float(x)*FPS) for x in sys.argv[3:]]; S=Image.new('RGB',(432*len(P),768)); [S.paste(frame(f).resize((432,768),Image.LANCZOS),(432*i,0)) for i,f in enumerate(P)]; S.save(sys.argv[2]); sys.exit()
    from multiprocessing import Pool
    p=subprocess.Popen(f"ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r {FPS} -i - -i {J['sound']} -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -level:v 4.0 -refs 4 -c:a aac -b:a 128k -movflags +faststart -shortest {sys.argv[2]}",shell=True,stdin=subprocess.PIPE)
    with Pool(5) as Q:
        for im in Q.imap(frame,range(N),4): p.stdin.write(im.tobytes())
    p.stdin.close(); sys.exit(p.wait())
