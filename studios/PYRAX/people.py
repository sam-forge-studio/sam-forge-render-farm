"""Illustrated characters: outlined, shaded, with faces. Drawn 3x and scaled down for clean edges."""
from PIL import Image, ImageDraw, ImageFilter, ImageChops
INK=(28,20,34); SKIN=(236,176,132); SHADE=(204,138,104); HAIR=(122,72,42); HI=(170,108,62)
K=3
LOOKS={"tilly":dict(top=(20,190,190),dark=(10,135,148),low=(245,232,205),hair=HAIR,h=330,head=62,long=True),
       "mum":dict(top=(236,222,196),dark=(196,178,152),low=(70,98,140),hair=(92,52,34),h=470,head=60,long=True),
       "dad":dict(top=(86,122,168),dark=(58,88,130),low=(205,188,156),hair=(78,56,40),h=500,head=60,long=False)}

def figure(who, mood="calm", point=0.0):
    """Returns an RGBA image; the feet sit at the bottom centre."""
    c=LOOKS[who]; h=c["h"]; r=c["head"]; W,H=520,h+40
    im=Image.new("RGBA",(W*K,H*K)); d=ImageDraw.Draw(im); cx=W/2; base=H-10
    S=lambda *p:[(x*K,y*K) for x,y in p]
    def limb(pts,w,col):
        for wid,fill in ((w+10,INK),(w,col)):
            d.line(S(*pts),fill=fill,width=int(wid*K),joint="curve")
            for x,y in (pts[0],pts[-1]): d.ellipse(S((x-wid/2,y-wid/2),(x+wid/2,y+wid/2)),fill=fill)
    def blob(box,col,line=5): d.ellipse([v*K for v in box],fill=col,outline=INK,width=line*K)
    def poly(pts,col):
        d.polygon(S(*pts),fill=col); d.line(S(*pts,pts[0],pts[1]),fill=INK,width=5*K,joint="curve")
    hy=base-h+r; neck=hy+r-4; waist=neck+(base-neck)*0.48; sw=r*0.95
    if c["long"]: poly([(cx-r-8,hy),(cx-r-22,hy+r*1.7),(cx,hy+r*1.35),(cx+r+22,hy+r*1.7),(cx+r+8,hy)],c["hair"])
    for s in (-1,1):                                   # legs and feet
        x=cx+s*r*0.42; limb([(x,waist),(x+s*5,base-14)],24,SKIN); blob((x+s*5-22,base-24,x+s*5+22,base),(240,120,70))
    hem=waist+(base-waist)*0.42
    poly([(cx-sw*0.75,waist-8),(cx+sw*0.75,waist-8),(cx+sw*0.95,hem),(cx+8,hem),(cx,waist+30),(cx-8,hem),(cx-sw*0.95,hem)],c["low"])
    poly([(cx-sw*0.8,neck+8),(cx+sw*0.8,neck+8),(cx+sw*0.78,waist),(cx-sw*0.78,waist)],c["top"])
    d.polygon(S((cx+sw*0.25,neck+12),(cx+sw*0.76,neck+12),(cx+sw*0.73,waist-4),(cx+sw*0.38,waist-4)),fill=c["dark"])
    sy=neck+28
    def arm(s,elbow,hand):
        limb([(cx+s*sw*0.75,sy),elbow,hand],22,SKIN); limb([(cx+s*sw*0.75,sy),((cx+s*sw*0.75+elbow[0])/2,(sy+elbow[1])/2)],30,c["top"])
        blob((hand[0]-17,hand[1]-17,hand[0]+17,hand[1]+17),SKIN,4)
    arm(-1,(cx-sw-22,sy+(waist-sy)*0.55),(cx-sw-26,waist+18))
    rest=((cx+sw+22,sy+(waist-sy)*0.55),(cx+sw+26,waist+18)); out=((cx+sw+52,sy-8),(cx+sw+112,sy-52))
    arm(1,*[tuple(a+(b-a)*point for a,b in zip(p,q)) for p,q in zip(rest,out)])
    limb([(cx,neck-12),(cx,neck+10)],26,SHADE)
    blob((cx-r,hy-r,cx+r,hy+r),SKIN)
    for s in (-1,1): blob((cx+s*r-11,hy-4,cx+s*r+11,hy+24),SKIN,4)
    top=[(cx-r-6,hy+6),(cx-r-2,hy-r*0.65),(cx-r*0.45,hy-r-12),(cx+r*0.35,hy-r-14),(cx+r,hy-r*0.6),(cx+r+6,hy+6),
         (cx+r*0.72,hy-r*0.3),(cx+r*0.3,hy-r*0.5),(cx-r*0.25,hy-r*0.28),(cx-r*0.72,hy-r*0.42)]
    poly(top,c["hair"]); d.arc([v*K for v in (cx-r*0.6,hy-r*0.95,cx+r*0.5,hy)],215,300,fill=HI,width=7*K)
    wide=mood=="alarm"
    for s in (-1,1):
        x=cx+s*r*0.38; y=hy+r*0.08; ew,eh=r*0.2,r*(0.29 if wide else 0.23)
        blob((x-ew,y-eh,x+ew,y+eh),(255,252,246),3)
        q=r*(0.11 if wide else 0.13); blob((x-q,y-q+2,x+q,y+q+2),(72,44,30),2)
        d.ellipse(S((x+1,y-q+3),(x+q*0.8,y-1)),fill=(255,255,255))
        lift=r*0.16 if wide else 0
        d.line(S((x-ew,y-eh-7-lift*(s<0 and 0.4 or 1)),(x,y-eh-13-lift),(x+ew,y-eh-7-lift*(s>0 and 0.4 or 1))),fill=INK,width=5*K,joint="curve")
        d.ellipse(S((x+s*14-13,hy+r*0.4),(x+s*14+13,hy+r*0.55)),fill=(230,140,120))
    d.line(S((cx+2,hy+r*0.2),(cx-6,hy+r*0.42),(cx+4,hy+r*0.44)),fill=SHADE,width=5*K,joint="curve")
    my=hy+r*0.66
    if wide: blob((cx-12,my-8,cx+12,my+18),(110,40,50),4)
    elif mood=="curious": blob((cx-8,my-3,cx+8,my+10),(110,40,50),3)
    else: d.arc([v*K for v in (cx-22,my-20,cx+22,my+8)],25,155,fill=INK,width=5*K)
    return im.resize((W,H),Image.LANCZOS)

def paste(scene, who, x, y, s, mood="calm", point=0.0, flip=False, rim=(255,214,150)):
    """x, y = where the feet touch. Adds a warm rim light and a ground shadow."""
    f=figure(who,mood,point)
    if flip: f=f.transpose(Image.FLIP_LEFT_RIGHT)
    f=f.resize((int(f.width*s),int(f.height*s)),Image.LANCZOS)
    a=f.getchannel("A"); edge=ImageChops.subtract(a,ImageChops.offset(a,-max(2,int(7*s)),max(2,int(5*s))))
    f.paste(Image.new("RGB",f.size,rim),(0,0),edge.point(lambda v:int(v*0.55)))
    f.putalpha(a)
    shadow=Image.new("L",scene.size,0); ImageDraw.Draw(shadow).ellipse((x-110*s,y-30*s,x+110*s,y+12*s),fill=120)
    scene.paste((25,14,20),(0,0),shadow.filter(ImageFilter.GaussianBlur(9)))
    scene.paste(f,(int(x-f.width/2),int(y-f.height+10*s)),f)
