"""Orthographic, shape-aware catalogue art, drawn from the final component grid."""
from pathlib import Path
from math import cos, sin, radians
from io import BytesIO
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from mcgen import render, components


def font(size,bold=False):
    variants = ['C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc',
                '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                '/System/Library/Fonts/PingFang.ttc','DejaVuSans.ttf']
    for path in variants:
        try: return ImageFont.truetype(path,size)
        except OSError: pass
    return ImageFont.load_default()


def _shape(state):
    name=render._base_name(state)
    if name=='snow':return [((0,0,0),(1,int(render.parse_state(state)[1].get('layers','1'))/8,1))]
    if name=='ladder': return [((0,0,0),(.13,1,1))]
    if name in ('poppy','oxeye_daisy','allium','azure_bluet','cornflower','lily_of_the_valley','pink_tulip'):
        return [((.35,0,.35),(.65,.68,.65))]
    if name=='bell':return [((.21,.22,.21),(.79,.98,.79))]
    if name=='anvil':return [((.2,0,.2),(.8,.18,.8)),((.3,.18,.3),(.7,.65,.7)),((.04,.65,.17),(.96,1,.83))]
    if name=='lectern':return [((0,0,0),(1,.15,1)),((.3,.15,.3),(.7,.8,.7)),((0,.8,0),(1,1,1))]
    if name=='cauldron':return [((.04,0,.04),(.96,1,.96))]
    return render._boxes(state) or [((0,0,0),(1,1,1))]


def portrait(g,cid,width=640,height=480):
    # Orthographic painter: front faces point north; positive X shows the side.
    scale=3
    W,H=width*scale,height*scale
    tilt=20 if cid.startswith('buildings.') else 26
    if cid.startswith('towers.'):tilt=15
    if cid in ('snapshot.courtyard','landscape.tree'):tilt=33
    yaw=32 if not cid.startswith('decorations.') else 15
    if cid.startswith('stairs.'):yaw=51
    if cid=='buildings.observatory':yaw=22
    if cid=='buildings.theatre':yaw=25;tilt=16
    if cid=='buildings.teahouse':yaw=28;tilt=29
    if cid=='buildings.chalet':yaw=26;tilt=18
    if cid=='buildings.forge':yaw=22;tilt=20
    a,b=radians(yaw),radians(tilt)
    ca,sa,cb,sb=cos(a),sin(a),cos(b),sin(b)
    def uv(x,y,z): return x*ca+z*sa, (x*sa-z*ca)*sb-y*cb
    positions=[(int(x),int(y),int(z)) for y,x,z in zip(*np.nonzero(g.blocks))]
    rev=cid=='windows.bay'
    if rev: positions=[(g.X-1-x,y,g.Z-1-z) for x,y,z in positions]
    positions.sort(key=lambda p:(p[0]+p[1]-p[2],p[1],p[0]))
    uv0=[uv(x,y,z) for x,y,z in positions]
    u,v=zip(*uv0);left,right=min(u),max(u)+ca+sa;top,base=min(v)-cb-ca*sb,max(v)+sa*sb
    s=min(.89*W/(right-left),.845*H/(base-top))
    ox,oy=(W-s*(right+left))/2,(H*.965-s*(top+base))/2
    def project(x,y,z):
        u,v=uv(x,y,z);return round(ox+u*s),round(oy+v*s)
    canvas=Image.new('RGB',(W,H),'#eef1ed'); shadow=Image.new('L',(W,H),0);sd=ImageDraw.Draw(shadow)
    for x,y,z in positions:
        if y: continue
        sd.polygon([project(x+dx+.34,0,z+dz+.27) for dx,dz in ((0,0),(1,0),(1,1),(0,1))],90)
    canvas.paste('#4c5961',(0,0,W,H),shadow.filter(ImageFilter.GaussianBlur(.48*s)))
    draw=ImageDraw.Draw(canvas,'RGBA'); cols=render.palette_colors(g.palette)*255
    names=[render._base_name(st) for st in g.palette]; boxes=[_shape(st) for st in g.palette]
    label=[('glass' in n or n=='water') for n in names]
    opaque={p for p in positions if not label[int(g.blocks[p[1],g.X-1-p[0] if rev else p[0],g.Z-1-p[2] if rev else p[2]])]}
    for x,y,z in positions:
        k=int(g.blocks[y,g.X-1-x if rev else x,g.Z-1-z if rev else z]); name=names[k]
        light=name in ('shroomlight','glowstone','lantern','sea_lantern','copper_bulb')
        alpha=151 if name=='water' else (86 if name=='glass' else 146) if label[k] else 255
        rgb=cols[k];grain=1+(((x*1237+y*43+z*1171)%31)-15)*.0024
        for lo,hi in boxes[k]:
            x0,y0,z0=x+lo[0],y+lo[1],z+lo[2];x1,y1,z1=x+hi[0],y+hi[1],z+hi[2]
            faces=[[(x0,y1,z0),(x0,y0,z0),(x1,y0,z0),(x1,y1,z0)],
                   [(x1,y1,z0),(x1,y0,z0),(x1,y0,z1),(x1,y1,z1)],
                   [(x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)]]
            for f,face in enumerate(faces):
                shade=(1.0,.755,1.105)[f]*grain
                if f<2 and (x,y+1,z) in opaque and (x+f,y+1,z-1+f) in opaque:shade*=.81
                if f==2 and (x-1,y+1,z) in opaque:shade*=.86
                if light:shade=max(shade,1.065)
                color=tuple(min(255,round(float(c)*shade+4)) for c in rgb)
                poly=[project(*pt) for pt in face]
                draw.polygon(poly,fill=color+(alpha,))
                if label[k]:
                    draw.line(poly+[poly[0]],fill=(224,251,255,175),width=max(1,int(s*.038)))
                else:
                    draw.line(poly+[poly[0]],fill=(25,30,39,33),width=max(1,int(s*.022)))
                    if f==2:draw.line(poly[:2],fill=(255,254,232,55),width=max(1,int(s*.032)))
    return canvas.resize((width,height),Image.Resampling.LANCZOS)


def png(g,cid):
    data=BytesIO();portrait(g,cid).save(data,'PNG',optimize=True)
    return data.getvalue()


def sheet(folder, items, path, *, featured=False):
    cols=2 if featured else 4
    cw,ch=(680,535) if featured else (370,324)
    pad,gap,head=38,15,116
    rows=(len(items)+cols-1)//cols; width=pad*2+cols*cw+(cols-1)*gap
    page=Image.new('RGB',(width,head+rows*(ch+gap)+pad-12),'#152c32')
    d=ImageDraw.Draw(page);h1=font(36,True);h2=font(24 if featured else 20,True);small=font(17)
    d.text((pad,22),'子午建筑库    /    '+('六座新作' if featured else '构件图鉴'),font=h1,fill='#fcf6e7')
    d.text((pad,75),'MERIDIAN    1.1     •     '+('ARCHITECTURE' if featured else 'COLLECTION')+'      /      离线方块预览     ·     尺寸 X × Y × Z',font=small,fill='#98c7bd')
    d.text((width-pad,33),f'{len(items):02d}   ITEMS',font=font(24,True),fill='#ecc489',anchor='ra')
    for i,item in enumerate(items):
        x,y=pad+(i%cols)*(cw+gap),head+(i//cols)*(ch+gap);cid=item['id'];g=components.build(item)
        d.rounded_rectangle((x,y,x+cw,y+ch),14,fill='#eef1ed')
        with Image.open(folder/'previews'/f'{cid}.png') as src:
            im=src.convert('RGB');im.thumbnail((cw-18,ch-66),Image.Resampling.LANCZOS)
            page.paste(im,(x+(cw-im.width)//2,y+8))
        d.line((x+17,y+ch-53,x+cw-17,y+ch-53),fill='#cbd7d1',width=1)
        d.text((x+16,y+ch-43),item['name'],font=h2,fill='#173636')
        d.text((x+cw-17,y+ch-40),f'{g.X} × {g.Y} × {g.Z}',font=small,anchor='ra',fill='#476760')
    page.save(path,'PNG',optimize=True)
