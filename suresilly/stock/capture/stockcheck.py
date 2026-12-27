"""second opinion on the stock from Google's free pick-only model: grammar of every line, and which scam it is when shown blind"""
import sys; sys.argv=['x','google','gemini-decision-2','0']
from dec import dec as pick; import json,time
R=json.load(open('stock.json')); SC=dict(power='A fake message says the power will be cut over a bill',arrest='A fake police officer says you are under digital arrest',qr='A fake buyer sends a QR code and says scanning it brings you money',job='An easy work from home job asks for a deposit',kyc='A fake bank message about KYC',sim='A caller says your SIM will be blocked',lottery='A prize that needs a fee first')
bad=0
for r in R:
    Q={f'g{i}':{'type':'choice','instructions':f'Judge the grammar of this text: "{l}"','criteria':{'correct':'Correct everyday English, as a careful native speaker would say it','broken':'Has a missing word or a wrong verb form'}} for i,l in enumerate([r['hook']]+r['messages'])}
    Q['h']={'type':'choice','instructions':f'Which scam is this line from? "{r["hook"]}"','criteria':SC}; Q['m']={'type':'choice','instructions':f'Which scam is this message from? "{" ".join(r["messages"])}"','criteria':SC}
    for w in range(4):
        try: A=pick('Each question shows words used in one scam.',Q)['answers']; break
        except Exception as e: time.sleep(12)
    g=[round(A[k]['probabilities']['correct'],2) for k in Q if k[0]=='g']; h,m=(round(A[k]['probabilities'].get(r['scam'],0),2) for k in 'hm'); f=min(g)<.6 or h<.5 or m<.6; bad+=f; print(r['id'],'grammar',g,'hook clear',h,'message clear',m,'<-- look' if f else '',flush=True)
print('to look at:',bad)
