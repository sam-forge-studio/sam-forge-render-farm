"""One car world, drawn as vectors, filmed by a moving camera with 2.5D depth."""
import math, numpy as np
import driver
from depth import solid, orb, stage, reflect
from PIL import Image, ImageDraw, ImageFont
W,H=1080,1920
CYAN=(22,184,176); ICE=(214,252,248); TEAL=(12,112,110); RED=(255,70,60); INK=(8,11,16)
def S(t): t=min(max(t,0.0),1.0); return t*t*(3-2*t)
def font(n):
    for p in ("fonts/Montserrat-Black.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try: return ImageFont.truetype(p,n)
        except OSError: pass
    return ImageFont.load_default(n)

from depth import BG

class Cam:
    """x, y = world point in the middle of the screen; z = zoom; yaw = orbit angle."""
    def __init__(s,d,x,y,z,yaw=0.0): s.d,s.x,s.y,s.z,s.yaw=d,x,y,z,yaw
    def p(s,x,y,depth=0):
        u=(x-s.x)*math.cos(s.yaw)+depth*math.sin(s.yaw)
        k=1+(x-s.x)*math.sin(s.yaw)/2600
        return (W/2+u*s.z*k, 880+(y-s.y)*s.z*k)
    def poly(s,pts,fill=None,line=None,w=3,depth=0):
        q=[s.p(a,b,depth) for a,b in pts]
        if fill: solid(s.im,q,fill)
        if line: s.d.line(q+q[:2],fill=line,width=max(1,int(w*min(s.z,4))),joint="curve")
    def path(s,pts,col,w,depth=0):
        s.d.line([s.p(a,b,depth) for a,b in pts],fill=col,width=max(1,int(w*min(s.z,6))),joint="curve")
    def oval(s,x,y,rx,ry,fill=None,line=None,w=3,depth=0):
        s.poly([(x+rx*math.cos(t/40*6.283),y+ry*math.sin(t/40*6.283)) for t in range(40)],fill,line,w,depth)

BODY=[(-480,110),(-470,0),(-330,-40),(-170,-190),(150,-200),(290,-50),(450,-10),(490,50),(485,130),(-470,135)]

def car(c,bag=0.0,crush=0.0,lean=0.0,belt=True,wires=0.0,hot=0.0,now=0.0,vent=0.0,split=0.0):
    nose=lambda pts:[(x-crush*max(x-300,0)/190*80,y) for x,y in pts]
    c.poly(nose(BODY),(24,32,44),(70,90,112),4,depth=-110)                      # far side of the shell
    for wx in (-310,330):
        c.oval(wx,135,78,78,(14,18,24),(60,72,90),6,depth=-110)
    c.poly([(-222,-92),(-198,-96),(-166,6),(-178,24),(-198,20),(-232,-70)],(52,64,86),(120,140,170),2)   # seat
    c.poly([(-206,42),(-70,44),(-60,58),(-74,68),(-206,66)],(52,64,86),(120,140,170),2)
    c.poly([(-236,-132),(-214,-136),(-208,-100),(-228,-96)],(52,64,86),(120,140,170),2)
    c.path([(-190,68),(-186,128)],(80,94,120),8); c.path([(-96,68),(-92,128)],(80,94,120),8)
    c.path([(62,-5),(10,-40)],(90,102,120),14)                                   # steering column
    c.oval(14,-46,9,46,None,(150,164,184),4)                                     # wheel rim
    driver.draw(c,lean,belt)
    if bag<=0: c.oval(12,-52,12,28,(232,238,244),TEAL,3)
    if split>0 and bag<0.3:                                                       # wheel cover splitting open
        c.oval(14,-52,7,22,(8,14,22))
        for side_ in (-1,1):
            o=side_*split*22; c.poly([(2-split*10,-52+o),(22-split*4,-52+o),(20-split*4,-52+o+side_*27),(8-split*10,-52+o+side_*27)],(232,238,244),TEAL,2)
    if vent>0.02:
        for i in range(30):
            q_=(now*1.1+i/30)%1; s_=-1 if i%2 else 1
            x=-40+math.sin(i*7.3)*26+q_*26; y=-60+s_*(82+q_*40); r=(2+q_*8)*vent
            if y>-150: c.oval(x,y,r,r,None,(int(190-90*q_),int(225-90*q_),int(236-80*q_)),1.2)
    c.poly(nose(BODY),None,(178,196,214),6,depth=110)                            # near side, glassy outline
    c.path([(-170,-190),(-120,-40),(290,-50)],(130,150,172),4,depth=110); c.path([(-30,-195),(-30,130)],(100,118,140),4,depth=110)
    for wx in (-310,330):
        c.oval(wx,135,82,82,None,(178,196,214),7,depth=110); c.oval(wx,135,34,34,(90,104,124),depth=110)
    sx,sy=405-crush*45,70                                                        # front crash sensor
    c.poly([(sx-26,sy-22),(sx+26,sy-22),(sx+26,sy+22),(sx-26,sy+22)],(16,40,52),CYAN,3)
    c.poly([(-45,75),(65,75),(65,118),(-45,118)],(16,40,52),CYAN,3)              # control unit
    wire=[(sx-26,sy),(300,100),(65,96)]; out=[(10,75),(45,20),(14,-50)]
    c.path(wire,(52,80,96),4); c.path(out,(52,80,96),4)
    for pts,a in ((wire,wires*2),(out,wires*2-1)):
        if 0<a<1.05:
            i=min(int(a*(len(pts)-1)),len(pts)-2); f=a*(len(pts)-1)-i
            px=pts[i][0]+(pts[i+1][0]-pts[i][0])*f; py=pts[i][1]+(pts[i+1][1]-pts[i][1])*f
            c.path(pts[:i+1]+[(px,py)],CYAN,7); c.oval(px,py,11,11,ICE,CYAN,3)
    if c.z>5:                                                                    # inside the sensor chip
        dx=9*S(crush*1.4)+0.5*math.sin(now*30)*(crush>0)
        c.poly([(sx-21,sy-17),(sx+21,sy-17),(sx+21,sy+17),(sx-21,sy+17)],(10,20,30),TEAL,0.5)
        for k in range(-3,4): c.path([(sx-20,sy+k*4),(sx-13,sy+k*4)],TEAL,0.35); c.path([(sx+20,sy+k*4+2),(sx+13,sy+k*4+2)],TEAL,0.35)
        c.poly([(sx-8+dx,sy-13),(sx+2+dx,sy-13),(sx+2+dx,sy+13),(sx-8+dx,sy+13)],(150,230,245),ICE,0.4)
        for k in range(-3,4): c.path([(sx-8+dx,sy+k*4),(sx-13,sy+k*4)],ICE,0.4); c.path([(sx+2+dx,sy+k*4+2),(sx+13,sy+k*4+2)],ICE,0.4)
    if hot>0:
        for n in range(3):
            r=(20+n*24)*hot; c.oval(14,-50,r,r,None,(255,170-n*40,60),4,depth=40)
    if bag>0:
        pts,(cx,cy,rx,ry)=driver.bag_outline(bag,vent,lean)
        q=[c.p(x,y) for x,y in pts]; m=c.p(cx,cy)
        orb(c.im,q,m[0],m[1],rx*c.z,ry*c.z)
        if bag<0.9:
            for j in (-.45,0,.45): c.path([(cx-rx*.6,cy+j*ry),(cx-rx*.1,cy+j*ry+ry*.14),(cx+rx*.55,cy+j*ry-ry*.06)],(150,166,192),2.2)
        if bag>0.35:
            c.oval(cx+rx*.12,cy,rx*.62,ry*.66,None,(190,202,218),1.2)
            for k in (-2.3,-1.2,-.1,1.0,2.1,3.14):
                c.path([(cx+rx*.64*math.cos(k),cy+ry*.68*math.sin(k)),(cx+rx*.86*math.cos(k+.12),cy+ry*.88*math.sin(k+.12))],(176,190,208),2)

def floor(c,now):
    c.path([(-2000,218),(2400,218)],(30,110,110),4)
def wall(c):
    c.poly([(505,-330),(640,-330),(640,218),(505,218)],(58,64,76),(120,130,148),4,depth=40)
    for y in range(-300,200,90): c.path([(505,y+70),(640,y)],(255,190,40),14,depth=40)

def particles(d,now,n=50,shift=0.0):
    r=np.random.default_rng(2)
    for _ in range(n):
        x=(r.uniform(0,W)+now*14-shift)%W; y=(r.uniform(200,1700)-now*r.uniform(5,30))%1500+200; q=r.uniform(1,4)
        d.ellipse((x-q,y-q,x+q,y+q),fill=(70,130,150))

def text(d,xy,s,size,fill="white",plate=False):
    while d.textlength(s,font=font(size))>W-100: size-=4
    if plate:
        w=d.textlength(s,font=font(size))/2+28
        d.rounded_rectangle((xy[0]-w,xy[1]-size*0.82,xy[0]+w,xy[1]+size*0.82),26,fill=(6,16,20),outline=CYAN,width=3)
    d.text(xy,s,font=font(size),fill=fill,anchor="mm",stroke_width=5,stroke_fill=INK)

def callout(d,c,wx,wy,s,tx,ty):
    a=c.p(wx,wy); d.line([a,(tx,ty+30)],fill=CYAN,width=4); d.ellipse((a[0]-9,a[1]-9,a[0]+9,a[1]+9),outline=ICE,width=4)
    text(d,(tx,ty),s,56,ICE)

def side(now,cam,**kw):
    x,y,z,yaw=cam
    if z<4: x+=7*math.sin(now*0.7)/z; y+=4*math.sin(now*0.53)/z; z*=1+0.012*math.sin(now*0.9); yaw+=0.018*math.sin(now*0.45)
    fy=880+(218-y)*z
    im=stage(now,x*min(z,3),fy); d=ImageDraw.Draw(im)
    c=Cam(d,x,y,z,yaw); c.im=im
    if z<4:
        for wx in (-310,330,0):
            p=c.p(wx,218); rx=(150 if wx else 420)*z; d.ellipse((p[0]-rx,p[1]-14*z,p[0]+rx,p[1]+14*z),fill=(2,6,8))
    floor(c,now)
    if kw.pop("barrier",True): wall(c)
    car(c,now=now,**kw)
    if z<4: reflect(im,c.p(x,218)[1])
    return im,d,c

def topdown(now,k):
    """Seen from above: a pothole jolt, then a slammed door, neither one fires the bag."""
    im=stage(now,0,1500); d=ImageDraw.Draw(im)
    d.rectangle((230,0,850,H),fill=(10,18,24))
    for x in (230,850): d.line((x,0,x,H),fill=(120,134,150),width=10)
    for y in range(-200,H,220):
        yy=y+(now*520)%220; d.line((540,yy,540,yy+110),fill=(90,100,116),width=10)
    second=k>0.55
    j=26*math.sin(now*55)*max(0,1-abs(k-0.3)*7)
    d.ellipse((600,1050,760,1140),fill=(2,3,5),outline=(90,80,60),width=6)
    cx=690+j; y=900
    solid(im,[(cx-130,y-170),(cx-105,y-235),(cx-55,y-260),(cx+55,y-260),(cx+105,y-235),(cx+130,y-170),(cx+130,y+190),(cx+100,y+248),(cx+50,y+260),(cx-50,y+260),(cx-100,y+248),(cx-130,y+190)],(20,96,100))
    solid(im,[(cx-88,y-130),(cx+88,y-130),(cx+105,y-30),(cx-105,y-30)],(40,70,86),False); solid(im,[(cx-102,y+80),(cx+102,y+80),(cx+84,y+160),(cx-84,y+160)],(40,70,86),False)
    if second:
        a=1.0*max(0,1-(k-0.55)*5); ex=cx-130-110*a; ey=y+10+60*a
        d.line((cx-130,y-80,ex,ey),fill=ICE,width=16)
    text(d,(W/2,600),"SLAMMED DOOR" if second else "POTHOLE",64,ICE)
    if (0.34<k<0.55) or k>0.78: text(d,(W/2,1240),"NO DEPLOY",80,CYAN)
    return im

def driver_view(now,bag,vent):
    im=stage(now); d=ImageDraw.Draw(im)
    d.polygon([(0,260),(W,260),(980,820),(100,820)],fill=(40,66,86))
    d.polygon([(470,820),(610,820),(820,260),(260,260)],fill=(30,44,60))
    d.rectangle((0,820,W,H),fill=(16,20,28)); d.line((0,820,W,820),fill=(120,140,162),width=8)
    d.ellipse((190,900,890,1600),outline=(150,166,188),width=58)
    d.ellipse((440,1150,640,1350),fill=(56,68,86),outline=CYAN,width=6)
    for x in (110,970): d.ellipse((x-95,1180,x+95,1330),fill=(206,160,128),outline=INK,width=6)
    if bag>0:
        r=520*bag*(1-0.22*vent)
        d.ellipse((540-r,1120-r*0.95,540+r,1120+r*0.95),fill=(236,241,246),outline=(150,170,188),width=8)
        for t in range(8):
            a=t*0.785+0.3; d.line((540+math.cos(a)*r*0.45,1120+math.sin(a)*r*0.45,540+math.cos(a)*r*0.9,1120+math.sin(a)*r*0.85),fill=(196,208,220),width=9)
    if vent>0:
        for side_ in (-1,1):
            for n in range(26):
                u=(now*1.7+n/26)%1; x=540+side_*(330+u*260); y=1120+math.sin(n*7)*140*(0.3+u); q=8+u*30
                d.ellipse((x-q,y-q,x+q,y+q),outline=(150,200,214),width=4)
    return im
