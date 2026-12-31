"""The flat, faceless driver from the character sheet, drawn smooth (2x, then scaled down)."""
import math
from depth import solid
from PIL import Image, ImageDraw
SKIN=(232,168,124); SKIN2=(203,138,98); JACKET=(58,66,82); SHIRT=(222,226,232); PANT=(48,56,72); SHOE=(70,80,98)
CY=(22,184,176); LINE=(9,13,19); RIM=(150,166,188); K=2
HEAD_R=34

def pose(lean):
    head=(-150+lean*95,-105+lean*18)
    return head, (head[0]-12, head[1]+56), (-188,28)

def capsule(a,ra,b,rb):
    g=math.atan2(b[1]-a[1],b[0]-a[0])
    return ([(a[0]+ra*math.cos(g+1.5708+i*math.pi/12),a[1]+ra*math.sin(g+1.5708+i*math.pi/12)) for i in range(13)]+
            [(b[0]+rb*math.cos(g-1.5708+i*math.pi/12),b[1]+rb*math.sin(g-1.5708+i*math.pi/12)) for i in range(13)])
def ring(c,r,n=48): return [(c[0]+r*math.cos(i/n*6.283),c[1]+r*math.sin(i/n*6.283)) for i in range(n)]

class Layer:
    def __init__(s,cam):
        s.cam=cam
        pts=[cam.p(x,y) for x in (-260,90) for y in (-175,140)]
        x0=max(int(min(p[0] for p in pts))-12,0); y0=max(int(min(p[1] for p in pts))-12,0)
        x1=min(int(max(p[0] for p in pts))+12,cam.im.width); y1=min(int(max(p[1] for p in pts))+12,cam.im.height)
        s.ok=x1>x0 and y1>y0
        if s.ok:
            s.box=(x0,y0); s.im=Image.new("RGBA",((x1-x0)*K,(y1-y0)*K),(0,0,0,0)); s.d=ImageDraw.Draw(s.im)
    def q(s,pts):
        return [((a-s.box[0])*K,(b-s.box[1])*K) for a,b in (s.cam.p(x,y) for x,y in pts)]
    def w(s,v): return max(1,int(v*s.cam.z*K))
    def group(s,shapes,col):
        """outline all shapes first, then fill: joints come out seamless"""
        qs=[s.q(p) for p in shapes]
        for extra,c in ((5.0,RIM),(2.8,LINE)):
            for q in qs: s.d.line(q+q[:2],fill=c,width=s.w(extra),joint="curve")
        for q in qs: solid(s.im,q,col,False)
    def line(s,pts,col,w):
        q=s.q(pts); width=s.w(w); r=width/2
        s.d.line(q,fill=col,width=width,joint="curve")
        for x,y in (q[0],q[-1]): s.d.ellipse((x-r,y-r,x+r,y+r),fill=col)
    def paste(s):
        small=s.im.resize((s.im.width//K,s.im.height//K),Image.LANCZOS); s.cam.im.paste(small,s.box,small)

def draw(cam,lean=0.0,belt=True):
    L=Layer(cam)
    if not L.ok: return
    head,sh,hip=pose(lean)
    knee=(-82,30); ankle=(-34,100)
    L.group([capsule(hip,23,knee,18),capsule(knee,18,ankle,11)],PANT)
    L.group([[(-45,96),(-26,95),(-10,108),(4,113),(4,124),(-24,124),(-46,116)]],SHOE)
    L.line([(-44,119),(3,120)],RIM,3)
    L.group([capsule((head[0]-6,head[1]+22),10,(sh[0]+6,sh[1]),12)],SKIN2)
    L.group([capsule(sh,27,hip,22)],JACKET)
    L.group([capsule((sh[0]+12,sh[1]-10),9,(hip[0]+18,hip[1]-14),9)],SHIRT)
    if belt:
        path=[(-222,-78),(sh[0]+2,sh[1]-20),(sh[0]+22,sh[1]+12),(hip[0]+6,hip[1]-2)]
        for pts in (path,[(hip[0]-10,hip[1]+2),(hip[0]+36,hip[1]-2)]):
            L.line(pts,(8,94,92),12); L.line(pts,CY,8); L.line([(x-1.5,y-1) for x,y in pts],(170,250,240),1.4)
        L.group([ring((hip[0]+6,hip[1]),8)],(208,216,228)); L.group([ring((hip[0]+6,hip[1]),3.2)],(224,72,62))
    L.group([ring(head,HEAD_R)],SKIN)
    crescent=[(head[0]+HEAD_R*.92*math.cos(t),head[1]+HEAD_R*.92*math.sin(t)) for t in [1.9+i*.13 for i in range(20)]]
    crescent+=[(head[0]+HEAD_R*.6*math.cos(t)-HEAD_R*.14,head[1]+HEAD_R*.8*math.sin(t)) for t in [4.37-i*.13 for i in range(20)]]
    L.d.polygon(L.q(crescent),fill=SKIN2)
    hand=(2,-52)
    el=((sh[0]+hand[0])/2-6, max((sh[1]+hand[1])/2+24,-12))
    L.group([capsule(el,12,(hand[0]-12,hand[1]+4),8.5),capsule((sh[0]+8,sh[1]-4),13,el,12)],SHIRT)
    L.group([capsule((sh[0]+2,sh[1]-7),18,((sh[0]+el[0])/2+2,(sh[1]+el[1])/2-3),14.5)],JACKET)
    L.group([capsule((hand[0]-9,hand[1]+3),8,(hand[0]+2,hand[1]-2),10),capsule((hand[0]-3,hand[1]-6),4.5,(hand[0]+11,hand[1]-13),3.6)],SKIN)
    for k in (-1,4,9): L.line([(hand[0]+2,hand[1]-4+k*.8),(hand[0]+11,hand[1]-6+k*.8)],SKIN2,1.6)
    L.paste()

def bag_outline(g,vent,lean):
    """side-view airbag. Where the head meets it, the fabric wraps around the head."""
    k=1-0.16*vent; cx=12-52*g; cy=-52-10*g
    rx=max(76*g*k,6); ry=max(92*g*k,12); head,_,_=pose(lean); R=HEAD_R-13
    crumple=max(0.0,1-min(g,1.0))*0.17
    pts=[]
    for i in range(96):
        t=i/96*6.283; wob=1+0.015*math.sin(t*7)+crumple*(math.sin(t*9+1)+0.6*math.sin(t*15))
        x=cx+rx*wob*math.cos(t); y=cy+ry*wob*math.sin(t)
        d=math.hypot(x-head[0],y-head[1])
        if d<R and x<cx and head[0]<cx-20:
            x=head[0]+(x-head[0])*R/max(d,1); y=head[1]+(y-head[1])*R/max(d,1)
        pts.append((x,y))
    return pts,(cx,cy,rx,ry)
