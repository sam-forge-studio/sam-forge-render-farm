"""v5 scenes: layered beach with real characters, drawback, and one continuous sea cross-section."""
import math, numpy as np
from PIL import Image, ImageDraw, ImageFont
import fx, scenes as sc, people as P
W,H,S=1080,1920,fx.smooth
ORANGE=(255,90,31); TEAL=(20,190,190)
MARK={}   # shot start times, filled by make.py

def cam(im,z,cx=540,cy=960):
    w,h=W/z,H/z; x=min(max(cx-w/2,0),W-w); y=min(max(cy-h/2,0),H-h)
    return im.resize((W,H),Image.BICUBIC,box=(x,y,x+w,y+h))

LIGHT={"gold":((24,36,78),(246,150,92),(0.7,0.36)),"day":((40,110,190),(196,226,240),(0.25,0.14)),
       "dusk":((30,22,60),(214,96,90),(0.8,0.41))}

def shore_bg(now,out=0.0,light="gold",froth=0.0):
    """Sky, sea, wet sand. out: 0 = normal tide, 1 = sea far back with the seabed showing."""
    top,low,sun=LIGHT[light]; shore=0.70-0.20*out
    a=sc.sky(now,top,low,sun)
    t=np.clip((sc.yy/960-0.46)/0.54,0,1)[...,None]
    sand=np.array((168,124,88.))*(1-t)+np.array((92,62,52.))*t+((sc.F-0.5)*46)[...,None]
    bed=((sc.yy/960>shore)&(sc.yy/960<0.70))[...,None]
    sand=np.where(bed,sand*0.55+np.array((10,26,30.))+(np.clip(np.sin(sc.yy/4+sc.N*22),0,1)*60)[...,None],sand)
    a=np.where((sc.yy>=0.46*960)[...,None],sand,a)
    a=sc.sea(a,now,0.46,shore,sun=sun[0])
    im=sc.img(a); d=ImageDraw.Draw(im)
    d.line([(x,H*shore+14*math.sin(x/90+now*2)+7*math.sin(x/31-now*3)) for x in range(0,W+30,30)],fill=(246,236,224),width=10)
    r=np.random.default_rng(3)
    for i in range(70):                                   # rocks, pools and fish left behind
        x,y=r.uniform(0,W),r.uniform(0.50,0.69)*H; s=r.uniform(8,24)
        if y<H*shore+24: continue
        if i%4==0:
            j=6*math.sin(now*14+i); c=(206,214,222)
            d.ellipse((x-s,y-s/2.4,x+s,y+s/2.4),fill=c,outline=P.INK,width=3)
            d.polygon([(x+s,y),(x+s*1.8,y-s/2+j),(x+s*1.8,y+s/2+j)],fill=c,outline=P.INK)
        elif i%4==1: d.ellipse((x-s*3,y-s/2,x+s*3,y+s/2),fill=(70,130,142))
        else: d.ellipse((x-s*1.3,y-s/1.6,x+s*1.3,y+s/1.6),fill=(58,42,44),outline=P.INK,width=3)
    if froth>0:
        r=np.random.default_rng(11)
        for i in range(int(230*froth)):
            x=r.uniform(0,W); y=r.uniform(0.52,shore)*H-((now*26+i*7)%40); q=4+13*abs(math.sin(now*3+i))
            d.ellipse((x-q,y-q,x+q,y+q),fill=(214,232,232) if i%3==0 else None,outline=(255,250,240),width=4)
    return im

def front_palms(im,now):
    d=ImageDraw.Draw(im); sc.palm(d,-30,H*0.96,1.1,now); sc.palm(d,1100,H*0.95,0.9,now)
    return im

def family(now,k):
    im=shore_bg(now,0.1,"day",0.4+0.4*k)
    P.paste(im,"dad",250,1500,1.05); P.paste(im,"mum",420,1520,1.05)
    P.paste(im,"tilly",710,1560,1.2,"curious",S(k*2-0.4))
    return cam(front_palms(im,now),1.0+0.12*S(k),600,1150)

def closeup(now,k):
    im=shore_bg(now,0.25,"gold",1.0)
    P.paste(im,"tilly",360,1780,2.1,"curious",S(k*3))
    return cam(im,1.05+0.3*S(k*2.5),520,1150)             # fast push at the start

def face(now,k):
    im=shore_bg(now,0.3,"gold",1.0)
    P.paste(im,"tilly",540,2330,4.3,"alarm" if k>0.4 else "curious")
    return cam(im,1.0+0.1*S(k),540,900)

def tug(now,k):
    im=shore_bg(now,0.45,"dusk",0.8)
    pull=14*abs(math.sin(now*7))
    P.paste(im,"dad",850,1540,1.25,"alarm" if k>0.5 else "curious",flip=True)
    P.paste(im,"mum",330,1560,1.35,"alarm" if k>0.35 else "curious")
    P.paste(im,"tilly",610-pull,1620,1.45,"alarm",1.0)
    ImageDraw.Draw(im).line([(420,1330),(520-pull,1400)],fill=P.SKIN,width=26)
    return cam(front_palms(im,now),1.04+0.08*S(k),540,1200)

def drawback(now,k):
    out=S(k*1.5); im=shore_bg(now,out,"day")
    P.paste(im,"mum",250,1620,0.9,"alarm",flip=True); P.paste(im,"tilly",430,1660,0.95,"alarm",1.0)
    d=ImageDraw.Draw(im)
    if k>0.25:                                            # arrow: the sea is leaving
        d.line([(860,1300),(860,1040)],fill=ORANGE,width=30); d.polygon([(815,1060),(905,1060),(860,975)],fill=ORANGE)
    return cam(front_palms(im,now),1.12-0.1*S(k),540,1050)

def uphill(now,k):
    im=sc.sea(sc.sky(now,(40,90,160),(255,190,130),(0.22,0.3)),now,0.5,1.0,sun=0.22); im=sc.img(im); d=ImageDraw.Draw(im)
    d.polygon([(0,H),(0,1700),(420,1520),(1080,900),(1080,H)],fill=(46,96,66),outline=P.INK)
    d.line([(80,1780),(480,1540),(980,1070)],fill=(198,164,116),width=60,joint="curve")
    for n,(who,off,s) in enumerate((("dad",0.34,0.6),("mum",0.20,0.62),("tilly",0.06,0.7),("mum",-0.1,0.55),("dad",-0.22,0.55))):
        u=min(max(off+k*0.5,0),1); x=300+u*680; y=1650-u*570-abs(math.sin(now*9+n))*16
        P.paste(im,who,x,y,s,"alarm")
    d.line([(960,1060),(960,880)],fill=P.INK,width=12); d.polygon([(960,885),(1060,915),(960,950)],fill=TEAL,outline=P.INK)
    return cam(im,1.0+0.1*S(k),600,1200)

def classroom(now,k,font):
    im=Image.new("RGB",(W,H),(214,170,122)); d=ImageDraw.Draw(im)
    d.rectangle((0,1400,W,H),fill=(122,82,60))
    d.rectangle((50,430,1030,1120),fill=(28,82,66),outline=(140,96,60),width=26)
    crest=160+600*S(k)
    d.line([(x,940-(40+170*S(k))*math.exp(-((x-crest)/100)**2)+8*math.sin(x/30+now*3)) for x in range(90,800,8)],fill=(238,246,240),width=12)
    for n,t in enumerate(("1. SEA ACTS STRANGE","2. WATER FROTHS OR PULLS BACK","3. RUN TO HIGH GROUND")):
        if k>n*0.22: d.text((100,510+n*84),t,font=font(44),fill=ORANGE if n==2 else (250,244,206),anchor="lm")
    P.paste(im,"dad",890,1470,1.25,"calm",1.0,flip=True)
    for x,who,y,s in ((200,"tilly",1760,1.35),(540,"tilly",1820,1.5),(890,"tilly",1780,1.35)):
        P.paste(im,who,x,y,s,"curious")
    return cam(im,1.0+0.08*S(k),540,900)

# ---------------- one continuous cross-section: seafloor -> wave -> slope -> beach ----------------
X=sc.xx[0]; Y=sc.yy

def jet(d,x,y):
    d.polygon([(x-110,y-14),(x+80,y-18),(x+125,y),(x+80,y+18),(x-110,y+12)],fill=(236,240,246),outline=P.INK)
    d.polygon([(x-10,y),(x-70,y+80),(x-30,y+80),(x+50,y)],fill=(190,200,214),outline=P.INK)
    d.polygon([(x-100,y-12),(x-135,y-75),(x-105,y-75),(x-55,y-14)],fill=ORANGE,outline=P.INK)

def house(d,x,y):
    d.rectangle((x-70,y-110,x+70,y),fill=(240,222,190),outline=P.INK,width=5)
    d.polygon([(x-90,y-108),(x,y-185),(x+90,y-108)],fill=(190,80,60),outline=P.INK)
    d.rectangle((x-18,y-60,x+18,y),fill=(100,66,50),outline=P.INK,width=4)

def section(now,total_age,font):
    t0=MARK["quake"]; hit=t0+1.2; go=MARK["lift"]; near=MARK["near"]; up=MARK["up"]; end=MARK["end"]
    # wave position along the world (half-res pixels); the slope starts at 1700
    wx=float(np.interp(now,[go,go+1.2,near,up,end],[300,420,1600,2180,2230]))
    camx=float(np.interp(now,[go+1.0,near,up],[30,1330,1970]))
    camy=float(np.interp(now,[t0,hit+0.6,go+1.2],[260,260,0]))   # starts low, tilts up
    xw=X+camx; yw=Y+camy
    lift=S((now-hit)/0.35)
    amp=float(np.interp(now,[hit,hit+0.5,go+1,near,up,end],[0,36,16,20,190,200]))
    wid=float(np.interp(now,[hit,near,up],[90,130,60]))
    src=np.where(xw<wx,np.exp(-((xw-wx)/(wid*1.6))**2),np.exp(-((xw-wx)/wid)**2))
    surface=(400-amp*src+3*np.sin(xw/22+now*3)).astype(np.float32)
    floor=np.interp(xw,[0,1700,1950,2250,2340,2700],[860,860,720,450,372,360]).astype(np.float32)
    floor=floor-44*lift*((xw>210)&(xw<400))+(sc.N[0]-0.5)*24*(floor>400)
    top,low=np.array((30,60,124.)),np.array((250,170,112.))
    k=np.clip(yw/400,0,1)[...,None]; a=top*(1-k)+low*k
    depth=np.clip((yw-surface)/470,0,1)[...,None]
    water=np.array((34,150,172.))*(1-depth)+np.array((3,20,48.))*depth
    rays=np.clip(np.sin((xw+yw*0.35)/23+now*1.4),0,1)**4
    water+=(rays*np.clip(1-depth[...,0]*1.8,0,1)*50)[...,None]
    a=np.where((yw>=surface)[...,None],water,a)
    a+=(np.exp(-np.abs(yw-surface)/2.6)*190*(yw>=surface-4))[...,None]
    rock=np.array((74,52,46.))+((sc.F-0.5)*80+np.sin(yw/13+sc.N*16)*14)[...,None]
    rock=np.where(((yw-floor)<14)[...,None],np.where((xw>1900)[...,None],np.array((212,166,110.)),np.array((150,108,84.))),rock)
    a=np.where((yw>=floor)[...,None],rock,a)
    glow=(now>hit)*math.exp(-2*max(now-hit,0))
    a+=(np.exp(-np.hypot(xw-300,yw-900)/80)*(60+260*glow))[...,None]*np.array((1,0.36,0.1))
    im=sc.img(a); d=ImageDraw.Draw(im)
    sx=lambda x:(x-camx)*2; sy=lambda y:(y-camy)*2
    for i,(x0,y0) in enumerate([(j*97%2000,470+j*53%330) for j in range(46)]):  # bubbles rising
        x=sx(x0); y=sy(430+(y0-430-now*40)%380); q=4+i%5*2
        if -20<x<W+20: d.ellipse((x-q,y-q,x+q,y+q),outline=(170,224,232),width=3)
    if 0<=now-hit<2.2:                                    # quake rings
        for n in range(3):
            r=(now-hit-n*0.22)*620
            if r>30: d.arc((sx(300)-r,sy(830)-r,sx(300)+r,sy(830)+r),200,340,fill=ORANGE,width=10)
    bx=sx(wx-260 if now<near else wx)
    if go+1<now<near:                                     # ship for scale
        sc.ship(d,sx(wx+90),sy(400)-amp*0.6,1.2)
    if MARK["deep"]<=now<MARK["foot"]:
        u=(now-MARK["deep"])/(MARK["foot"]-MARK["deep"]); x=80+u*760
        jet(d,x,640)
        d.text((W/2,540),"AS FAST AS A JET",font=font(50),fill="white",anchor="mm",stroke_width=5,stroke_fill="black")
    if MARK["foot"]<=now<near:
        x=sx(wx); d.line((x,sy(400-amp),x,sy(400)),fill=ORANGE,width=10)
    if sx(2460)<W+200:
        house(d,sx(2440),sy(362)); 
        P.paste(im,"dad",sx(2330),sy(376),0.34,"alarm",flip=True)
    if near<=now:
        mph=int(np.interp(now,[near,up],[500,30]))
        d.text((W/2,590),"about %d mph"%(round(mph/10)*10),font=font(56),fill="white",anchor="mm",stroke_width=5,stroke_fill="black")
    u=min(max((now-t0)/(up-t0),0),1)                      # progress line, quake to shore
    d.line((140,430,940,430),fill="white",width=8)
    d.ellipse((140+800*u-22,408,140+800*u+22,452),fill=ORANGE)
    for x,s,anc in ((140,"QUAKE","lm"),(940,"SHORE","rm")):
        d.text((x,485),s,font=font(50),fill="white",anchor=anc,stroke_width=4,stroke_fill="black")
    return im
