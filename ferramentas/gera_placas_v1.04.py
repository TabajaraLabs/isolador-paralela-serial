import pcbnew, sys, math, shutil
from gera_esquemas_v1_04 import parse
def q(s): return str(s)[1:-1] if str(s).startswith('"') else str(s)
def find(x,k): return [c for c in x if isinstance(c,list) and c and str(c[0])==k]
def one(x,k): 
    r=find(x,k); return q(r[0][1]) if r else ''
def load(path):
    t=parse(open(path).read())
    comps={one(c,'ref'):dict(v=one(c,'value'),f=one(c,'footprint'),ts=one(c,'tstamps')) for c in find(find(t,'components')[0],'comp')}
    nets={one(x,'name'):[(one(k,'ref'),one(k,'pin')) for k in find(x,'node')] for x in find(find(t,'nets')[0],'net')}
    return comps,nets
V='1.04'; LIB='/usr/share/kicad/footprints'
MM=pcbnew.FromMM; VEC=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
def bbox(fp):
    fp.BuildCourtyardCaches(); b=fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    if b.GetWidth()<=0: b=fp.GetBoundingBox(False,False)
    return [pcbnew.ToMM(v) for v in (b.GetLeft(),b.GetTop(),b.GetRight(),b.GetBottom())]
def run(n,W,H):
    comps,nets=load(f'out/{n}/isolador_{n}_v{V}.net')
    B=pcbnew.BOARD(); CX,CY=150,120
    fps={}; pins={}
    for r,d in comps.items():
        lib,name=d['f'].split(':'); nm=name
        if lib=='Connector_Dsub': nm=name.replace('_Pins_','_Male_').replace('_Socket_','_Female_')
        fp=pcbnew.FootprintLoad(f'{LIB}/{lib}.pretty',nm); assert fp,name
        fp.SetFPID(pcbnew.LIB_ID(lib,name)); fp.SetReference(r); fp.SetValue(d['v'])
        fp.SetPath(pcbnew.KIID_PATH('/'+d['ts']))
        if lib=='Connector_Dsub':
            for p in fp.Pads():
                if p.GetNumber()=='0': p.SetNumber('SH')
        B.Add(fp); fps[r]=fp
    for k,v in nets.items():
        ni=pcbnew.NETINFO_ITEM(B,k); B.Add(ni)
        for r,p in v:
            found=False
            for pad in fps[r].Pads():
                if pad.GetNumber()==p: pad.SetNet(ni); found=True
            assert found,(r,p)
            pins[(r,p)]=k
    # lado de cada componente: conectividade sem passar pelos optos
    optos=[r for r,d in comps.items() if '2630' in d['v']]
    par={}
    def f(a):
        par.setdefault(a,a)
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for k,v in nets.items():
        rs=[r for r,p in v if r not in optos]
        for r in rs[1:]: par[f(r)]=f(rs[0])
    pcroot=f([r for r,p in nets['/GND_PC'] if r not in optos][0]); devroot=f([r for r,p in nets['/GND_DEV'] if r not in optos][0])
    assert pcroot!=devroot
    side={}
    for r in comps:
        if r in optos: continue
        assert f(r) in (pcroot,devroot),r
        side[r]=-1 if f(r)==pcroot else 1
    occ=[]; placed={}
    def padxy(r,p):
        for pad in fps[r].Pads():
            if pad.GetNumber()==p: q=pad.GetPosition(); return (pcbnew.ToMM(q.x)-CX, pcbnew.ToMM(q.y)-CY)
    def put(r,x,y,rot,center=True):
        fp=fps[r]; fp.SetOrientationDegrees(rot); fp.SetPosition(VEC(CX,CY))
        b=bbox(fp)
        dx,dy=((b[0]+b[2])/2-CX,(b[1]+b[3])/2-CY) if center else (0,0)
        fp.SetPosition(VEC(CX+x-dx,CY+y-dy))
        b=bbox(fp); occ.append((b[0]-CX,b[1]-CY,b[2]-CX,b[3]-CY)); placed[r]=(x,y)
    def size(r,rot):
        fp=fps[r]; old=(fp.GetPosition().x,fp.GetPosition().y,fp.GetOrientationDegrees()); fp.SetOrientationDegrees(rot); fp.SetPosition(VEC(CX,CY)); b=bbox(fp); fp.SetOrientationDegrees(old[2]); fp.SetPosition(pcbnew.VECTOR2I(old[0],old[1])); return b[2]-b[0], b[3]-b[1]
    def auto(r,x,y,rot,s):
        w,h=size(r,rot); G=0.635
        cands=sorted(((i*G)**2*3+(j*G)**2,i*G,j*G) for i in range(-24,25) for j in range(-130,131))
        for _,i,j in cands:
            px,py=x+i,y+j
            a=(px-w/2,py-h/2,px+w/2,py+h/2)
            if (s<0 and a[2]>-2.9) or (s>0 and a[0]<2.9) or a[0]<-W+.5 or a[2]>W-.5 or a[1]<-H/2+.5 or a[3]>H/2-.5: continue
            if any(a[0]<o[2]+.2 and a[2]>o[0]-.2 and a[1]<o[3]+.2 and a[3]>o[1]-.2 for o in occ): continue
            put(r,px,py,rot); return
        raise RuntimeError('sem lugar '+r)
    # conectores D: borda da placa a 10,54 mm do pino 1 (eixo y do footprint)
    for r in ('J1','J2'):
        s=side[r]; rot=90 if s>0 else -90
        fp=fps[r]; fp.SetOrientationDegrees(rot); fp.SetPosition(VEC(CX,CY))
        ys=[padxy(r,p.GetNumber())[1] for p in fp.Pads()]
        xs=[padxy(r,p.GetNumber())[0] for p in fp.Pads() if p.GetNumber()=='1']
        assert xs
        put(r, s*(W-10.54), -(min(ys)+max(ys))/2, rot, center=False)
        out=max(s*padxy(r,'14')[0], s*padxy(r,'1')[0]) if len([1 for p in fp.Pads()])>12 else None
    # USB e borne na borda de baixo
    for r,fx in (('J3',-W*0.55),('J4',W*0.55)):
        best=None
        for rot in (0,90,180,270):
            fp=fps[r]; fp.SetOrientationDegrees(rot); fp.SetPosition(VEC(CX,CY)); b=bbox(fp)
            pads=[padxy(r,p.GetNumber()) for p in fp.Pads()]
            ext=(b[3]-CY)-max(p[1] for p in pads)
            if r=='J4': ext=(b[2]-b[0])-(b[3]-b[1])/10 if ext>=4 else ext
            if best is None or ext>best[0]: best=(ext,rot)
        rot=best[1] if r=='J3' else 0; w,h=size(r,rot); put(r,fx,H/2-h/2+(0.5 if r=='J3' else -0.5),rot)
    for i,(sx,sy) in enumerate([(-1,-1),(1,-1),(-1,1),(1,1)]):
        fp=pcbnew.FootprintLoad(f'{LIB}/MountingHole.pretty','MountingHole_3.2mm_M3')
        fp.SetFPID(pcbnew.LIB_ID('MountingHole','MountingHole_3.2mm_M3')); fp.SetReference(f'H{i+1}'); fp.SetValue('M3')
        fp.SetAttributes(pcbnew.FP_BOARD_ONLY|pcbnew.FP_EXCLUDE_FROM_BOM|pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        fp.Reference().SetVisible(False); B.Add(fp); fps[f'H{i+1}']=fp; put(f'H{i+1}',sx*(W-4),sy*(H/2-4),0)
    # optos em coluna, na ordem das referencias; saida do lado do seu terra
    def onum(r): return int(r[1:])
    opt=sorted(optos,key=onum); P=11.0
    y0=-(len(opt)-1)*P/2-3
    for i,r in enumerate(opt):
        rot=0 if pins[(r,'5')]=='/GND_DEV' else 180
        put(r,0,y0+i*P,rot)
    X=dict(r=8.5,ic=18.0,ic2=31.0,led=(39 if n=='paralela' else 44))
    power=('/GND_PC','/GND_DEV')
    def isp(k): return k in power or '+5' in k or 'VCC' in k or k.startswith('unconnected')
    def near(r):  # pinos vizinhos ja posicionados
        out=[]
        for (rr,p),k in pins.items():
            if rr!=r or isp(k): continue
            for a,q in nets[k]:
                if a!=r and a in placed: out.append(padxy(a,q))
        return out
    leds=sorted([r for r in comps if r[0]=='D'],key=onum)
    for s in (-1,1):
        L=[r for r in leds if side[r]==s]; LP=8.0 if n=='paralela' else 9.0
        for i,r in enumerate(L):
            put(r,s*X['led'],(i-(len(L)-1)/2)*LP-(3 if n=='paralela' else 0),0 if s<0 else 180)
    ics=[r for r in comps if r[0]=='U' and r not in optos]
    def wanty(r):
        a=near(r); return sum(p[1] for p in a)/len(a) if a else 0
    for s in (-1,1):
        cols={}
        for r in ics:
            if side[r]!=s: continue
            cols.setdefault('ic2' if 'MAX' in comps[r]['v'] else 'ic',[]).append(r)
        for c,L in cols.items():
            L.sort(key=wanty)
            hs=[size(r,0)[1] for r in L]; gap=4.5 if n=='paralela' else 8
            tot=sum(hs)+gap*(len(L)-1); y=-tot/2
            for r,h in zip(L,hs):
                auto(r,s*X[c],y+h/2,0,s); y+=h+gap
    if 'JP1' in comps: auto('JP1',side['JP1']*29,near('JP1')[0][1] if near('JP1') else 40,0,side['JP1'])
    rest=[r for r in comps if r not in placed]
    # passivos ligados aos optos
    for r in sorted([r for r in rest if r[0]=='R'],key=onum):
        s=side[r]; o=None; led=None
        for p in ('1','2'):
            k=pins[(r,p)]
            if isp(k): continue
            for a,q in nets[k]:
                if a in optos: o=padxy(a,q)
                if a[0]=='D' and a in comps: led=padxy(a,q)
        if o: auto(r,s*X['r'],o[1],0,s)
        elif led: auto(r,led[0]-s*6,led[1],0,s)
    # capacitores com um pino de sinal (bomba de carga do MAX232)
    decl=[]
    for r in sorted([r for r in rest if r[0]=='C'],key=onum):
        s=side[r]; sig=[pins[(r,p)] for p in '12' if not isp(pins[(r,p)])]
        a=[(x,q) for k in sig for x,q in nets[k] if x[0]=='U']
        if a:
            x,q=a[0]; px,py=padxy(x,q); cx=placed[x][0]
            auto(r,cx+(6.8 if px>cx else -6.8),py,0,s)
        else: decl.append(r)
    for s in (-1,1):
        alvo=[x for x in ics+optos if (side.get(x)==s) or (x in optos)]
        alvo=[x for x in ics if side[x]==s]+[x for x in optos if (pins[(x,'5')]==('/GND_DEV' if s>0 else '/GND_PC'))]
        C=[r for r in decl if side[r]==s]
        for i,r in enumerate(C):
            if i<len(alvo):
                x=alvo[i]; vcc=max(fps[x].Pads(),key=lambda p:0).GetNumber()
                cnt=len(list(fps[x].Pads())); px,py=padxy(x,str(cnt if x not in optos else 8))
                if x in optos: auto(r,s*X['r'],py-(0.3 if py<placed[x][1] else -0.3),0,s)
                else: auto(r,placed[x][0]+(3 if px>placed[x][0] else -3),placed[x][1]-size(x,0)[1]/2-1.3,0,s)
            else: auto(r,s*X['ic2'],H/2-20,0,s)
    for r in sorted([r for r in comps if r not in placed],key=lambda r:(r[0],onum(r))):
        a=near(r); s=side[r]
        x=sum(p[0] for p in a)/len(a) if a else s*27; y=sum(p[1] for p in a)/len(a) if a else 0
        if r[0]=='R': x=s*27 if n=='paralela' else s*25
        auto(r,x,y,0,s)
    # textos
    def text(t,x,y,size=1.0,layer=pcbnew.F_SilkS,just=0):
        o=pcbnew.PCB_TEXT(B); o.SetText(t); o.SetLayer(layer); o.SetPosition(VEC(CX+x,CY+y))
        o.SetTextSize(VEC(size,size)); o.SetTextThickness(MM(size*0.15)); o.SetHorizJustify(just); B.Add(o)
    for r,fp in fps.items():
        ref=fp.Reference(); fp.Value().SetVisible(False)
        if r[0] in 'RCD': ref.SetLayer(pcbnew.F_Fab); ref.SetPosition(fp.GetBoundingBox(False,False).Centre()); ref.SetTextSize(VEC(.6,.6)); ref.SetTextThickness(MM(.1))
        elif r[0]=='U':
            b=bbox(fp); ref.SetPosition(VEC((b[0]+b[2])/2,(b[1]+b[3])/2)); ref.SetTextAngle(pcbnew.EDA_ANGLE(90,pcbnew.DEGREES_T)); ref.SetTextSize(VEC(1,1))
    for r in leds:
        x,y=placed[r]; s=side[r]
        text(comps[r]['v'],x+s*3.6,y,0.9,just=-1 if s>0 else 1)
    if 'JP1' in fps: fps['JP1'].Reference().SetLayer(pcbnew.F_Fab)
    text('LADO PC',-22,-H/2+3,1.8); text('LADO ISOLADO',22,-H/2+3,1.8)
    text(f'Tabajara Labs - isolador {n} v{V}',22,-H/2+6,1.0)
    xj,yj=placed['J4']; text('+5V    GND',xj,yj-7.5,1.0)
    if n=='paralela':
        for i,t in enumerate(['JP1 (um jumper so):','1-2  SPP (so saida)','3-4  EPP','5-6  nINIT baixo = leitura','7-8  nSELIN baixo = leitura','9-10 nAUTOFD baixo = leitura']):
            text(t,-52,-H/2+9+i*1.8,1.0,just=-1)
    def line(x1,y1,x2,y2,layer,w=0.15):
        o=pcbnew.PCB_SHAPE(B); o.SetShape(pcbnew.SHAPE_T_SEGMENT); o.SetStart(VEC(CX+x1,CY+y1)); o.SetEnd(VEC(CX+x2,CY+y2)); o.SetLayer(layer); o.SetWidth(MM(w)); B.Add(o)
    for a,b_ in (((-W,-H/2),(W,-H/2)),((W,-H/2),(W,H/2)),((W,H/2),(-W,H/2)),((-W,H/2),(-W,-H/2))):
        line(*a,*b_,pcbnew.Edge_Cuts,0.1)
    # barreira: tracejado fora dos optos + area proibida para cobre
    gaps=[(placed[r][1]-5.4,placed[r][1]+5.4) for r in opt]
    y=-H/2+6
    while y<H/2-2:
        if not any(a<y+1.5 and b_>y for a,b_ in gaps):
            for x in (-2.4,2.4): line(x,y,x,y+1.5,pcbnew.F_SilkS,0.2)
        y+=2.5
    z=pcbnew.ZONE(B); z.SetIsRuleArea(True)
    ls=pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.SetZoneName('BARREIRA DE ISOLACAO')
    o=z.Outline(); o.NewOutline()
    for x,y in ((-2.4,-H/2),(2.4,-H/2),(2.4,H/2),(-2.4,H/2)): o.Append(MM(CX+x),MM(CY+y))
    B.Add(z)
    pro=f'out/{n}/isolador_{n}_v{V}.kicad_pro'; keep=open(pro).read()
    pcbnew.SaveBoard(f'out/{n}/isolador_{n}_v{V}.kicad_pcb',B); open(pro,'w').write(keep)
    # conferencia propria
    bad=[r for r in comps if r not in optos and any(side[r]*padxy(r,p.GetNumber())[0]<2.9 for p in fps[r].Pads())]
    print(n,len(fps),'footprints; lado errado:',bad,'tracks:',len(B.GetTracks()))
run('paralela',64,184); run('serial',70,112)
