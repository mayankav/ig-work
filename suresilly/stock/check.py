"""Every screen in the stock must hold its words, find all three signs, and have the clock and camera cut-out. python check.py [id ...]"""
import json,os,sys,numpy as np
from real import load,screen
from build import spec
bad=0
for r in json.load(open('stock.json')):
    if sys.argv[1:] and r['id'] not in sys.argv[1:]: continue
    p=f"screens/{r['id']}.png"
    if not os.path.exists(p): print(r['id'],'no picture yet'); bad+=1; continue
    try:
        J=spec(r,''); a,S,num=load(J['real'],J['message']); e=[]
        if [len(S[i]) for i in sorted(S)]!=[len(s['words'].split()) for s in r['signs'] if 'words' in s]: e.append('signs')
        if a[100,603].sum()>30: e.append('camera')
        if (a[60:130,150:330].sum(2)<150).sum()<300: e.append('clock')
        if any(b[0]<60 or b[2]>1150 or b[3]>1800 for w in S.values() for b in w): e.append('sign outside the chat')
    except Exception as x: e=[repr(x)[:120]]
    bad+=bool(e); print(r['id'],e or 'ok')
print('problems:',bad); sys.exit(bool(bad))
