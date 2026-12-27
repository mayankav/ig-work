"""One finished Reel from the stock, no AI and no Mac needed. python build.py power-1 out.mp4 [preview seconds...]
stock.json = the words, screens/ = real Messages pictures, art/ + sound/ = the approved animations, facts.json = the official rules"""
import sys,os,json,subprocess,tempfile
H=os.path.dirname(os.path.abspath(__file__)); run=lambda *a:subprocess.run(a,check=True)
def wrap(t): w=t.split(); i=min((max(len(' '.join(w[:i])),len(' '.join(w[i:]))),i) for i in range(1,len(w)))[1]; return ' '.join(w[:i])+'\n'+' '.join(w[i:])
def spec(r,frames):
    m=' '.join(r['messages'])
    marked=[s for s in r['signs'] if 'words' in s]                                   # a first sign without words points at the sender's number
    for s in marked: assert m.count(s['words'])==1,s; m=m.replace(s['words'],f"[[{s['words']}]]")
    return dict(json.load(open(f'{H}/facts.json'))[r['scam']],hook='“'+wrap(r['hook'])+'”',message=m,signs=[s['label'] for s in r['signs']],first=1+len(r['signs'])-len(marked),real=f"{H}/screens/{r['id']}.png",frames=frames,sound=f"{H}/sound/{r['scam']}.flac")
if __name__=='__main__':
    r=next(x for x in json.load(open(f'{H}/stock.json')) if x['id']==sys.argv[1]); out=os.path.abspath(sys.argv[2])
    with tempfile.TemporaryDirectory() as d:
        run('ffmpeg','-y','-loglevel','error','-i',f"{H}/art/{r['scam']}.mp4",'-start_number','0',f'{d}/%04d.png'); json.dump(spec(r,d),open(f'{d}/s.json','w'),ensure_ascii=False)
        code=subprocess.run([sys.executable,'teach.py',f'{d}/s.json',out]+sys.argv[3:],cwd=H).returncode
    sys.exit(code)                                                                 # so the last error line is the real one
