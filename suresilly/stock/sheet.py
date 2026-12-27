"""One picture per scam with all its chats, opening lines and signs. python sheet.py power out.png"""
import sys,json,numpy as np
from PIL import Image,ImageDraw
from real import load
from type import font
from build import spec
R=[r for r in json.load(open('stock.json')) if r['scam']==sys.argv[1]]; W,H=700,870; COL=[(222,38,32),(215,120,0),(0,105,230)]; n=-(-len(R)//3); o=Image.new('RGB',(W*3,H*n),(245,245,247))
for i,r in enumerate(R):
    J=spec(r,''); a,S,_=load(J['real'],J['message']); im=Image.fromarray(a.clip(0,255).astype('uint8')); d=ImageDraw.Draw(im)
    for k,B in S.items():
        for b in B: d.rectangle([b[0],b[3]+3,b[2],b[3]+10],fill=COL[k-1])
    g=(abs(a[600:1700,60:200]-[233,233,235]).sum(-1)<8).sum(1)>60; e=600+max(i for i in range(1100) if g[i] and g[max(0,i-30):i].all()); d.rectangle([0,e+34,1206,2622],fill='white'); c=im.crop((30,625,1000,1260)); c=c.resize((W-60,round(635*(W-60)/970))); x,y=i%3*W,i//3*H
    o.paste((255,255,255),(x+12,y+12,x+W-12,y+H-12)); d=ImageDraw.Draw(o); d.text((x+30,y+40),r['id'].replace('-',' '),font=font(24,500),fill=(134,134,139)); d.text((x+30,y+78),'“'+r['hook']+'”',font=font(38,650),fill=(29,29,31)); o.paste(c,(x+30,y+140))
    for k,s in enumerate(r['signs']): d.text((x+36,y+650+k*58),f"{k+1}   {s['label']}",font=font(34,560),fill=COL[k])
o.save(sys.argv[2])
