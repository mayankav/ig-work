from PIL import Image,ImageDraw,ImageFont
def font(s,w=600):
    f=ImageFont.truetype('Inter-Variable.ttf',s); f.set_variation_by_axes([32,w]); return f
def put(im,t,s=112,y=400,w=600,col='#1d1d1f'):
    d=ImageDraw.Draw(im); f=font(s,w); tr=-.034*s; wd=lambda x:sum(d.textlength(c,font=f)+tr for c in x)-tr
    L=t.split('\n'); y-=(len(L)-1)*s*.54
    for l in L:
        x=540-wd(l)/2
        for c in l: d.text((x,y),c,font=f,fill=col,anchor='lm'); x+=d.textlength(c,font=f)+tr
        y+=s*1.08
    return im
