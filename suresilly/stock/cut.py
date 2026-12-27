"""Frames + words + sound -> Reel. python cut.py out.mp4 [preview frame numbers...]"""
import sys,subprocess,numpy as np
from PIL import Image,ImageDraw,ImageFilter
from type import font
FPS=30; N=300; io=lambda u:(lambda u:1-(1-u)**3)(min(1,max(0,u)))
def words(t,s,y,w=600,col=(29,29,31)):            # one transparent layer per line, letters spaced once so nothing jumps
    im=Image.new('RGBA',(1080,1920),col+(0,)); d=ImageDraw.Draw(im); f=font(s,w); tr=-.034*s if s>50 else 0; W=lambda x:sum(d.textlength(c,font=f)+tr for c in x)-tr; L=t.split('\n'); y-=(len(L)-1)*s*.56
    for l in L:
        x=540-W(l)/2
        for c in l: d.text((x,y),c,font=f,fill=col+(255,),anchor='lm'); x+=d.textlength(c,font=f)+tr
        y+=s*1.12
    return im
LN=[(words('“Your power cuts\noff tonight.”',112,430),None,2.75),(words('Real power cut alerts\ndon’t come from a\npersonal number.',92,385),4.55,7.0),(words('Send this to\nyour parents.',112,430),7.35,None),(words('Official warning: MSEDCL, Maharashtra’s power company',30,1500,500,(110,110,115)),4.8,None)]
def frame(i):
    t=i/FPS; a=np.asarray(Image.open(f'full/{i:04d}.png').convert('RGB').resize((1080,1920),Image.LANCZOS)).astype(np.float32)/255
    a=np.clip(a/.957,0,1); a=np.where(a>.9,.9+(a-.9)*.95,a); im=Image.fromarray((a*255+np.random.default_rng(i).uniform(-.6,.6,a.shape)+.5).clip(0,255).astype(np.uint8)).convert('RGBA')
    for L,x,y in LN:
        k=1. if x is None else io((t-x)/.55); o=1. if y is None else 1-io((t-y)/.30)
        if t<(x or 0) or o<=0: continue
        q=L
        if k<1: q=q.filter(ImageFilter.GaussianBlur((1-k)*9)); q=q.transform(q.size,Image.AFFINE,(1,0,0,0,1,-(1-k)*22))
        if o<1: q=q.filter(ImageFilter.GaussianBlur((1-o)*7))
        al=np.asarray(q)[...,3].astype(np.float32)*k*o; q=q.copy(); q.putalpha(Image.fromarray(al.astype(np.uint8))); im=Image.alpha_composite(im,q)
    return im.convert('RGB')
if __name__=='__main__':
    if len(sys.argv)>2:
        F=[int(x) for x in sys.argv[2:]]; W=Image.new('RGB',(360*len(F),640)); [W.paste(frame(f).resize((360,640),Image.LANCZOS),(360*i,0)) for i,f in enumerate(F)]; W.save(sys.argv[1]); sys.exit()
    from multiprocessing import Pool
    p=subprocess.Popen(f'ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r {FPS} -i - -i sound2.wav -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 256k -movflags +faststart -shortest {sys.argv[1]}',shell=True,stdin=subprocess.PIPE)
    with Pool(5) as P:
        for im in P.imap(frame,range(N),4): p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait()
