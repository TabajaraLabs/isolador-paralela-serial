#!/usr/bin/env python3
"""Gera os esquemas (.kicad_sch) dos isoladores paralelo e serial. Uso: gera.py SAIDA VERSAO"""
import sys, os, re, uuid, json

SYM = '/usr/share/kicad/symbols'
G = 1.27

# ---------------- leitura das bibliotecas ----------------
def parse(s):
    toks = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', s)
    st = [[]]
    for t in toks:
        if t == '(':
            st.append([])
        elif t == ')':
            x = st.pop(); st[-1].append(x)
        else:
            st[-1].append(t)
    return st[0][0]

def dump(x, ind=0):
    if not isinstance(x, list):
        return x
    if all(not isinstance(i, list) for i in x):
        return '(' + ' '.join(x) + ')'
    out = '('
    for k, i in enumerate(x):
        if isinstance(i, list):
            out += '\n' + '  ' * (ind + 1) + dump(i, ind + 1)
        else:
            out += ('' if k == 0 else ' ') + i
    return out + ')'

_libs = {}
def libsym(lib, name):
    if lib not in _libs:
        t = parse(open(f'{SYM}/{lib}.kicad_sym').read())
        _libs[lib] = {e[1].strip('"'): e for e in t if isinstance(e, list) and e[0] == 'symbol'}
    s = _libs[lib][name]
    ext = [e for e in s if isinstance(e, list) and e[0] == 'extends']
    if ext:  # achata "extends"
        base = ext[0][1].strip('"')
        b = libsym(lib, base)
        props = {e[1]: e for e in s if isinstance(e, list) and e[0] == 'property'}
        new = []
        for e in b:
            if e is b[1]:
                new.append(f'"{name}"'); continue
            if isinstance(e, list) and e[0] == 'property' and e[1] in props:
                new.append(props[e[1]]); continue
            if isinstance(e, list) and e[0] == 'symbol':
                e = [e[0], e[1].replace(base, name, 1)] + e[2:]
            new.append(e)
        return new
    return s

def pins(sym):
    res = {}
    for sub in sym:
        if isinstance(sub, list) and sub[0] == 'symbol':
            unit = int(sub[1].strip('"').rsplit('_', 2)[1])
            for p in sub:
                if isinstance(p, list) and p[0] == 'pin':
                    d = {e[0]: e for e in p if isinstance(e, list)}
                    num = d['number'][1].strip('"')
                    at = d['at']
                    res.setdefault(num, (unit, float(at[1]), float(at[2]), int(float(at[3]))))
    return res

def U():
    return str(uuid.uuid4())

# ---------------- folha ----------------
class Sheet:
    def __init__(self, projeto, titulo, paper, ver):
        self.projeto, self.titulo, self.paper, self.ver = projeto, titulo, paper, ver
        self.uuid = U()
        self.libs, self.items, self.parts = {}, [], {}
        self.nets = {}   # net -> [(ref,pino)]
        self.cnt = {}

    def ref(self, pre):
        self.cnt[pre] = self.cnt.get(pre, 0) + 1
        return f'{pre}{self.cnt[pre]}'

    def part(self, ref, lib, name, x, y, value=None, fp='', angle=0, mirror=False, unit=1):
        x, y = round(x / G) * G, round(y / G) * G
        key = f'{lib}:{name}'
        if key not in self.libs:
            s = list(libsym(lib, name)); s[1] = f'"{key}"'
            self.libs[key] = s
        pn = pins(libsym(lib, name))
        if ref not in self.parts:
            self.parts[ref] = dict(pins=pn, units={}, lib=key, value=value or name, fp=fp)
        self.parts[ref]['units'][unit] = (x, y, angle, mirror)
        small = name in ('R_Small', 'C_Small', 'R', 'C')
        if name == 'LED':
            rx, ry, vx, vy, just, sz = x - 4.5, y - 2.2, x + 4.5, y - 2.2, '', 1.0
        elif small:
            if angle == 90:
                rx, ry, vx, vy, just = x, y - 1.9, x, y + 1.9, ''
            else:
                rx, ry, vx, vy, just = x + 2.2, y - 1.3, x + 2.2, y + 1.3, ' (justify left)'
            sz = 1.0
        elif name == 'MAX232':
            rx, ry, vx, vy, just, sz = x + 3, y - 22, x + 3, y + 22, ' (justify left)', 1.27
        else:
            ys = [p[2] for p in pn.values() if p[0] in (unit, 0)] or [0]
            top, bot = max(ys), min(ys)
            off = 6.35 if name.startswith('HCPL') else 0
            h_top = max(top, off) + 3.8
            if '541' in name: h_top = 19.0
            h_bot = max(-bot, off) + 3.8
            if '541' in name: h_bot = 19.0
            rx, ry, vx, vy, just, sz = x, y - h_top, x, y + h_bot, '', 1.27
            if name.startswith('HCPL'):
                rx, ry, vx, vy, just = x - 3.0, y - 9.2, x - 3.0, y + 9.2, (' (justify left)' if mirror else ' (justify right)')
        e = f'(symbol (lib_id "{key}") (at {x:.2f} {y:.2f} {angle}){" (mirror y)" if mirror else ""} (unit {unit})\n'
        e += f'  (in_bom yes) (on_board yes) (dnp no) (uuid {U()})\n'
        rot = 90 if angle == 90 else 0   # mantém o texto horizontal
        e += f'  (property "Reference" "{ref}" (at {rx:.2f} {ry:.2f} {rot}) (effects (font (size {sz} {sz})){just}))\n'
        e += f'  (property "Value" "{value or name}" (at {vx:.2f} {vy:.2f} {rot}) (effects (font (size {sz} {sz})){just}))\n'
        e += f'  (property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
        for num, p in pn.items():
            if p[0] in (unit, 0):
                e += f'  (pin "{num}" (uuid {U()}))\n'
        e += f'  (instances (project "{self.projeto}" (path "/{self.uuid}" (reference "{ref}") (unit {unit}))))\n)'
        self.items.append(e)
        return ref

    def pin(self, ref, num):
        p = self.parts[ref]
        unit, px, py, pa = p['pins'][str(num)]
        x, y, ang, mir = p['units'][unit if unit else 1]
        dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, -1), 270: (0, 1)}[pa]  # sentido para fora (lib, Y p/ cima)
        for _ in range(ang // 90):
            px, py = -py, px; dx, dy = -dy, dx
        if mir:
            px, dx = -px, -dx
        return (x + px, y - py), (dx, -dy)

    def wire(self, a, b):
        self.items.append(f'(wire (pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f})) (stroke (width 0) (type default)) (uuid {U()}))')

    def label(self, net, pos, d):
        ang = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[d]
        just = 'left' if ang in (0, 90) else 'right'
        self.items.append(f'(label "{net}" (at {pos[0]:.2f} {pos[1]:.2f} {ang}) (fields_autoplaced) (effects (font (size 1.0 1.0)) (justify {just} bottom)) (uuid {U()}))')

    def net(self, ref, num, net, stub=2.54):
        p, d = self.pin(ref, num)
        q = (p[0] + d[0] * stub, p[1] + d[1] * stub)
        if stub:
            self.wire(p, q)
        self.label(net, q, d)
        self.nets.setdefault(net, []).append((ref, str(num)))

    def link(self, r1, n1, r2, n2, net):
        """fio reto entre dois pinos alinhados"""
        a, _ = self.pin(r1, n1); b, _ = self.pin(r2, n2)
        assert abs(a[1] - b[1]) < 0.01 or abs(a[0] - b[0]) < 0.01, (r1, n1, r2, n2, a, b)
        self.wire(a, b)
        self.label(net, a, (1, 0) if b[0] > a[0] else (-1, 0))
        self.nets.setdefault(net, []).extend([(r1, str(n1)), (r2, str(n2))])

    def nc(self, ref, num):
        p, _ = self.pin(ref, num)
        self.items.append(f'(no_connect (at {p[0]:.2f} {p[1]:.2f}) (uuid {U()}))')

    def text(self, s, x, y, size=2.0):
        s = s.replace('"', "'").replace('\n', '\\n')
        self.items.append(f'(text "{s}" (at {x:.2f} {y:.2f} 0) (effects (font (size {size} {size})) (justify left bottom)) (uuid {U()}))')

    def line(self, a, b):
        self.items.append(f'(polyline (pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f})) (stroke (width 0.6) (type dash)) (uuid {U()}))')

    def save(self, path):
        o = f'(kicad_sch (version 20230121) (generator eeschema)\n(uuid {self.uuid})\n(paper "{self.paper}")\n'
        o += f'(title_block (title "{self.titulo}") (date "2026-12-25") (rev "{self.ver}") (company "Tabajara Labs"))\n'
        o += '(lib_symbols\n' + '\n'.join(dump(s) for s in self.libs.values()) + '\n)\n'
        o += '\n'.join(self.items)
        o += '\n(sheet_instances (path "/" (page "1")))\n)\n'
        # nomes usados pelo KiCad 10
        for velho, novo in (('DB25_Plug', 'DB25_Pins'), ('DB25_Receptacle', 'DB25_Socket'), ('DE9_Plug', 'DE9_Pins'), ('DE9_Receptacle', 'DE9_Socket')):
            o = o.replace(velho, novo)
        open(path, 'w').write(o)

# ---------------- blocos comuns ----------------
FP_R = 'Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder'
FP_C = 'Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder'
FP_DIP = lambda n: f'Package_DIP:DIP-{n}_W7.62mm'
def FP_D(n, g):
    g = dict(Male='Pins', Female='Socket')[g]
    return f'Connector_Dsub:DSUB-{n}_{g}_Horizontal_P2.77x2.84mm_EdgePinOffset7.70mm_Housed_MountingHolesOffset9.12mm'

def res(s, x, y, val, n1, n2):
    r = s.part(s.ref('R'), 'Device', 'R_Small', x, y, val, FP_R, angle=90)
    a, _ = s.pin(r, 1); b, _ = s.pin(r, 2)
    l, rr = (1, 2) if a[0] < b[0] else (2, 1)
    s.net(r, l, n1); s.net(r, rr, n2)
    return r

def cap(s, x, y, val, n1, n2):
    c = s.part(s.ref('C'), 'Device', 'C_Small', x, y, val, FP_C)
    s.net(c, 1, n1, 1.27); s.net(c, 2, n2, 1.27)
    return c

def buf(s, x, y, ins, outs, oe, side, nota):
    """74HCT541: ins/outs = listas de redes (até 8). oe = rede do /OE1 (pino 1)."""
    u = s.part(s.ref('U'), '74xx', '74HCT541', x, y, '74HCT541', FP_DIP(20))
    for i in range(8):
        a, y_ = 2 + i, 18 - i
        if i < len(ins) and ins[i]:
            s.net(u, a, ins[i], 5.08); s.net(u, y_, outs[i], 5.08)
        else:
            s.net(u, a, f'GND_{side}', 5.08); s.nc(u, y_)
    s.net(u, 1, oe, 5.08); s.net(u, 19, f'GND_{side}', 5.08)
    s.net(u, 20, f'+5V_{side}', 1.27); s.net(u, 10, f'GND_{side}', 1.27)
    s.text(nota, x - 14, y - 22, 1.5)
    return u

def opto(s, x, y, ch, left_to_right=True, lx=60, ox=33):
    """HCPL-2630. ch = [(sinal_LED, sinal_saida, lado_LED, lado_saida)] (1 ou 2 canais)"""
    mir = not left_to_right
    u = s.part(s.ref('U'), 'Isolator', 'HCPL-2630', x, y, 'HCPL-2630', FP_DIP(8), mirror=mir)
    d = 1 if left_to_right else -1
    side_in = ch[0][2]; side_out = ch[0][3]
    # canal 1: anodo 1 / catodo 2 / saida 7 ; canal 2: anodo 4 / catodo 3 / saida 6
    for k, (an, ca, out) in enumerate([(1, 2, 7), (4, 3, 6)]):
        if k < len(ch):
            sig, osig = ch[k][0], ch[k][1]
            pa, _ = s.pin(u, an)
            r = s.part(s.ref('R'), 'Device', 'R_Small', pa[0] - d * 10.16, pa[1], '470', FP_R, angle=90)
            a, _ = s.pin(r, 1); b, _ = s.pin(r, 2)
            near = 1 if abs(a[0] - pa[0]) < abs(b[0] - pa[0]) else 2
            s.link(r, near, u, an, f'A_{sig}')
            s.net(r, 3 - near, f'+5V_{side_in}', 2.54)
            s.net(u, ca, sig, 20.32)
            s.net(u, out, osig, 5.08)
        else:
            s.nc(u, an); s.nc(u, ca); s.nc(u, out)
    for num, rede in ((8, f'+5V_{side_out}'), (5, f'GND_{side_out}')):
        p, dv = s.pin(u, num)
        q = (p[0], p[1] + dv[1] * 1.27); r = (q[0] + d * 5.08, q[1])
        s.wire(p, q); s.wire(q, r); s.label(rede, r, (d, 0))
        s.nets.setdefault(rede, []).append((u, str(num)))
    return u

def bank(s, x, y, titulo, rows, passo=5.08):
    s.text(titulo, x - 9, y - 4.5, 1.3)
    for i, (val, n1, n2) in enumerate(rows):
        res(s, x, y + i * passo, val, n1, n2)

def ledbank(s, x, y, titulo, side, rows, passo=7.62):
    """rows = [(nome, rede, nivel_ativo)]: aceso quando o sinal esta ativo"""
    s.text(titulo, x - 10, y - 7, 1.5)
    for i, (nome, rede, ativo) in enumerate(rows):
        yy = y + i * passo
        r = s.part(s.ref('R'), 'Device', 'R_Small', x, yy, '1k5', FP_R, angle=90)
        d = s.part(s.ref('D'), 'Device', 'LED', x + 12.7, yy, nome, 'LED_THT:LED_D3.0mm', angle=180)
        a, _ = s.pin(r, 1); b, _ = s.pin(r, 2)
        esq, dire = (1, 2) if a[0] < b[0] else (2, 1)
        s.net(r, esq, f'+5V_{side}' if ativo == 0 else rede)
        s.link(r, dire, d, 2, f'W_{side}_{d}')                         # anodo
        s.net(d, 1, rede if ativo == 0 else f'GND_{side}')   # catodo

def decoupling(s, x, y, side, n100):
    s.text(f'Desacoplamento lado {side} (um 100 nF junto de cada CI + 10 uF na entrada)', x, y - 11, 1.3)
    for i in range(n100):
        cap(s, x + i * 10.16, y, '100nF', f'+5V_{side}', f'GND_{side}')
    cap(s, x + n100 * 10.16, y, '10uF', f'+5V_{side}', f'GND_{side}')

def flags(s, x, y, nets):
    for i, n in enumerate(nets):
        f = s.part(f'#FLG0{i+1}', 'power', 'PWR_FLAG', x + i * 15.24, y, 'PWR_FLAG')
        s.net(f, 1, n, 2.54)

# ---------------- PARALELA ----------------
def paralela(ver):
    s = Sheet(f'isolador_paralela_v{ver}', 'Isolador optico de porta paralela (SPP / bidirecional / EPP / ECP por software)', 'A1', ver)
    D = [f'D{i}' for i in range(8)]
    CTL = ['nSTROBE', 'nAUTOFD', 'nINIT', 'nSELIN']
    STA = ['nACK', 'BUSY', 'PE', 'SELECT', 'nERROR']
    DBCTL = [1, 14, 16, 17]; DBSTA = [10, 11, 12, 13, 15]

    # conectores
    j1 = s.part('J1', 'Connector', 'DB25_Plug', 45, 150, 'DB25 MACHO (lado PC)', FP_D(25, 'Male'), mirror=True)
    j2 = s.part('J2', 'Connector', 'DB25_Receptacle', 790, 150, 'DB25 FEMEA (lado aparelho)', FP_D(25, 'Female'))
    for j, side, suf in ((j1, 'PC', 'P'), (j2, 'DEV', 'A')):
        for i in range(8):
            s.net(j, 2 + i, f'{suf}_{D[i]}', 7.62)
        for n, p in zip(CTL, DBCTL):
            s.net(j, p, f'{suf}_{n}', 7.62)
        for n, p in zip(STA, DBSTA):
            s.net(j, p, f'{suf}_{n}', 7.62)
        for p in range(18, 26):
            s.net(j, p, f'GND_{side}', 7.62)

    # --- IDA: PC -> aparelho ---
    s.text('IDA: PC --> APARELHO', 20, 30, 4)
    bank(s, 95, 45, 'Pull-ups entradas (PC)', [('10k', '+5V_PC', f'P_{d}') for d in D])
    bank(s, 95, 95, '', [('4k7', '+5V_PC', f'P_{n}') for n in CTL])
    buf(s, 160, 60, [f'P_{d}' for d in D], [f'K_{d}' for d in D], 'GND_PC', 'PC', 'Aciona LEDs: dados')
    buf(s, 160, 135, [f'P_{n}' for n in CTL] + ['REV'], [f'K_{n}' for n in CTL] + ['K_REV'], 'GND_PC', 'PC', 'Aciona LEDs: controle + REV')
    fwd = [(f'K_{d}', f'I_{d}') for d in D] + [(f'K_{n}', f'I_{n}') for n in CTL] + [('K_REV', 'A_REVOE')]
    y = 45
    for i in range(0, 13, 2):
        opto(s, 385, y, [(a, b, 'PC', 'DEV') for a, b in fwd[i:i + 2]]); y += 33.02
    bank(s, 470, 45, 'Pull-ups saidas dos optos', [('1k', '+5V_DEV', o) for _, o in fwd], 5.08)
    buf(s, 570, 60, [f'I_{d}' for d in D], [f'O_{d}' for d in D], 'A_REVOE', 'DEV', 'Dados -> aparelho (desliga em REV)')
    buf(s, 570, 135, [f'I_{n}' for n in CTL], [f'O_{n}' for n in CTL], 'GND_DEV', 'DEV', 'Controle -> aparelho')
    bank(s, 660, 45, 'Serie nas saidas', [('100', f'O_{x}', f'A_{x}') for x in D + CTL])

    # --- VOLTA: aparelho -> PC ---
    s.text('VOLTA: APARELHO --> PC', 20, 280, 4)
    bank(s, 735, 300, 'Pull-ups entradas (aparelho)', [('10k', '+5V_DEV', f'A_{x}') for x in D + STA])
    buf(s, 610, 320, [f'A_{d}' for d in D], [f'Q_{d}' for d in D], 'GND_DEV', 'DEV', 'Aciona LEDs: dados de volta')
    buf(s, 610, 395, [f'A_{n}' for n in STA], [f'Q_{n}' for n in STA], 'GND_DEV', 'DEV', 'Aciona LEDs: status')
    back = [(f'Q_{d}', f'V_{d}') for d in D] + [(f'Q_{n}', f'V_{n}') for n in STA]
    y = 305
    for i in range(0, 13, 2):
        opto(s, 385, y, [(a, b, 'DEV', 'PC') for a, b in back[i:i + 2]], left_to_right=False); y += 33.02
    bank(s, 300, 300, 'Pull-ups saidas dos optos', [('1k', '+5V_PC', o) for _, o in back])
    buf(s, 215, 320, [f'V_{d}' for d in D], [f'H_{d}' for d in D], 'nOE_REV', 'PC', 'Dados -> PC (liga so em REV)')
    buf(s, 215, 395, [f'V_{n}' for n in STA], [f'H_{n}' for n in STA], 'GND_PC', 'PC', 'Status -> PC')
    bank(s, 130, 300, 'Serie nas saidas', [('100', f'H_{x}', f'P_{x}') for x in D + STA])

    # --- LEDs indicadores ---
    ativo = dict(nSTROBE=0, nAUTOFD=0, nINIT=0, nSELIN=0, nACK=0, BUSY=1, PE=1, SELECT=1, nERROR=0, **{d: 1 for d in D})
    buf(s, 45, 232, [f'P_{d}' for d in D], [f'LP_{d}' for d in D], 'GND_PC', 'PC', 'So para LEDs: dados no DB25 (PC)')
    buf(s, 790, 232, [f'A_{d}' for d in D], [f'LA_{d}' for d in D], 'GND_DEV', 'DEV', 'So para LEDs: dados no DB25 (apar.)')
    ledbank(s, 105, 210, 'LEDs DADOS (PC)', 'PC', [(f'{d}', f'LP_{d}', 1) for d in D])
    ledbank(s, 175, 210, 'LEDs CONTROLE (PC)', 'PC', [(n, f'K_{n}', ativo[n]) for n in CTL])
    ledbank(s, 245, 210, 'LEDs STATUS (PC)', 'PC', [(n, f'H_{n}', ativo[n]) for n in STA])
    ledbank(s, 710, 210, 'LEDs DADOS (aparelho)', 'DEV', [(f'{d}', f'LA_{d}', 1) for d in D])
    ledbank(s, 640, 210, 'LEDs CONTROLE (aparelho)', 'DEV', [(n, f'O_{n}', ativo[n]) for n in CTL])
    ledbank(s, 570, 210, 'LEDs STATUS (aparelho)', 'DEV', [(n, f'Q_{n}', ativo[n]) for n in STA])

    # --- direcao ---
    s.text('DIRECAO DOS DADOS (lado PC)', 20, 455, 3)
    g = s.ref('U')
    for un, (x, y) in [(1, (80, 485)), (2, (135, 485)), (3, (190, 485)), (4, (135, 515)), (5, (45, 500))]:
        s.part(g, '74xx', '74HCT00', x, y, '74HCT00', FP_DIP(14), unit=un)
    s.net(g, 1, 'P_nAUTOFD'); s.net(g, 2, 'P_nSELIN'); s.net(g, 3, 'STB_ATIVO')
    s.net(g, 4, 'P_nSTROBE'); s.net(g, 5, 'STB_ATIVO'); s.net(g, 6, 'nOE_EPP')
    s.net(g, 9, 'nOE_REV'); s.net(g, 10, 'nOE_REV'); s.net(g, 8, 'REV')
    s.net(g, 12, 'GND_PC'); s.net(g, 13, 'GND_PC'); s.nc(g, 11)
    s.net(g, 14, '+5V_PC'); s.net(g, 7, 'GND_PC')
    jp = s.part('JP1', 'Connector_Generic', 'Conn_02x05_Odd_Even', 270, 490, 'MODO (1 jumper)',
                'Connector_PinHeader_2.54mm:PinHeader_2x05_P2.54mm_Vertical')
    for p, n in zip([1, 3, 5, 7, 9], ['+5V_PC', 'nOE_EPP', 'P_nINIT', 'P_nSELIN', 'P_nAUTOFD']):
        s.net(jp, p, n, 7.62)
    for p in [2, 4, 6, 8, 10]:
        s.net(jp, p, 'nOE_REV', 7.62)
    s.text('JP1 - usar UM jumper so:\n1-2  SPP / impressora: dados sempre PC -> aparelho\n3-4  EPP: automatico (nWrite alto E strobe baixo)\n5-6  ECP / bidirecional por software: nINIT baixo = leitura\n7-8  nSELIN baixo = leitura (programa proprio)\n9-10 nAUTOFD baixo = leitura (programa proprio)', 300, 500, 2)

    # --- alimentacao ---
    s.text('ALIMENTACAO: os dois lados sao independentes. NUNCA ligar GND_PC com GND_DEV.', 400, 520, 2.5)
    j3 = s.part('J3', 'Connector', 'USB_B', 420, 545, 'USB-B 5V (lado PC)', 'Connector_USB:USB_B_OST_USB-B1HSxx_Horizontal')
    s.net(j3, 1, '+5V_PC', 5.08); s.net(j3, 4, 'GND_PC', 5.08); s.nc(j3, 2); s.nc(j3, 3); s.nc(j3, 'SH') if 'SH' in s.parts[j3]['pins'] else s.nc(j3, 5)
    j4 = s.part('J4', 'Connector', 'Screw_Terminal_01x02', 790, 545, '5V lado aparelho',
                'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal')
    s.net(j4, 1, '+5V_DEV', 5.08); s.net(j4, 2, 'GND_DEV', 5.08)
    decoupling(s, 40, 565, 'PC', 13)
    decoupling(s, 540, 565, 'DEV', 12)
    flags(s, 440, 570, ['+5V_DEV', 'GND_DEV'])
    s.line((385, 25), (385, 510))
    s.text('BARREIRA DE ISOLAMENTO', 355, 22, 2.5)
    s.text('LADO PC', 250, 22, 4); s.text('LADO APARELHO', 450, 22, 4)
    return s

# ---------------- SERIAL ----------------
def max232(s, x, y, rx, tx, side, n):
    """rx = [(rede_DB9, rede_TTL)], tx = [(rede_TTL, rede_DB9)]"""
    u = s.part(s.ref('U'), 'Interface_UART', 'MAX232', x, y, 'MAX232', FP_DIP(16))
    for k, (inp, out) in enumerate([(13, 12), (8, 9)]):
        if k < len(rx):
            s.net(u, inp, rx[k][0], 5.08); s.net(u, out, rx[k][1], 5.08)
        else:
            s.nc(u, inp); s.nc(u, out)
    for k, (inp, out) in enumerate([(11, 14), (10, 7)]):
        if k < len(tx):
            s.net(u, inp, tx[k][0], 5.08); s.net(u, out, tx[k][1], 5.08)
        else:
            s.net(u, inp, f'GND_{side}', 5.08); s.nc(u, out)
    p = f'{side}{n}'
    for num, net in [(1, f'C1P_{p}'), (3, f'C1N_{p}'), (4, f'C2P_{p}'), (5, f'C2N_{p}'), (2, f'VSP_{p}'), (6, f'VSN_{p}')]:
        s.net(u, num, net, 5.08)
    s.net(u, 16, f'+5V_{side}', 1.27); s.net(u, 15, f'GND_{side}', 1.27)
    for i, (a, b) in enumerate([(f'C1P_{p}', f'C1N_{p}'), (f'C2P_{p}', f'C2N_{p}'), (f'VSP_{p}', f'+5V_{side}'), (f'GND_{side}', f'VSN_{p}')]):
        cap(s, x - 15.24 + i * 12.7, y + 45, '1uF', a, b)

def serial(ver):
    s = Sheet(f'isolador_serial_v{ver}', 'Isolador optico de porta serial RS-232 (9 fios completos)', 'A2', ver)
    pino = dict(DCD=1, RXD=2, TXD=3, DTR=4, DSR=6, RTS=7, CTS=8, RI=9)
    FWD = ['TXD', 'DTR', 'RTS']; BACK = ['RXD', 'DSR', 'CTS', 'DCD', 'RI']
    j1 = s.part('J1', 'Connector', 'DE9_Receptacle', 40, 160, 'DB9 FEMEA (lado PC)', FP_D(9, 'Female'), mirror=True)
    j2 = s.part('J2', 'Connector', 'DE9_Plug', 555, 160, 'DB9 MACHO (lado aparelho)', FP_D(9, 'Male'))
    for j, suf, side in ((j1, 'P', 'PC'), (j2, 'A', 'DEV')):
        for n, p in pino.items():
            s.net(j, p, f'{suf}_{n}', 7.62)
        s.net(j, 5, f'GND_{side}', 7.62)

    # RS232 <-> TTL
    s.text('RS-232 <-> TTL (lado PC)', 70, 40, 2.5)
    s.text('RS-232 <-> TTL (lado aparelho)', 480, 40, 2.5)
    for i in range(3):
        max232(s, 100, 80 + i * 100,
               [(f'P_{n}', f'T_{n}') for n in FWD[i:i + 1]] if False else [(f'P_{n}', f'T_{n}') for n in FWD[2 * i:2 * i + 2]],
               [(f'V_{n}', f'P_{n}') for n in BACK[2 * i:2 * i + 2]], 'PC', i + 1)
        max232(s, 500, 80 + i * 100,
               [(f'A_{n}', f'T_{n}_A') for n in BACK[2 * i:2 * i + 2]],
               [(f'I_{n}', f'A_{n}') for n in FWD[2 * i:2 * i + 2]], 'DEV', i + 1)

    buf(s, 185, 90, [f'T_{n}' for n in FWD] + [f'V_{n}' for n in BACK], [f'K_{n}' for n in FWD] + [f'LP_{n}' for n in BACK], 'GND_PC', 'PC', 'Aciona optos (ida) + LEDs')
    buf(s, 415, 240, [f'T_{n}_A' for n in BACK] + [f'I_{n}' for n in FWD], [f'Q_{n}' for n in BACK] + [f'LA_{n}' for n in FWD], 'GND_DEV', 'DEV', 'Aciona optos (volta) + LEDs')
    ledbank(s, 180, 175, 'LEDs (lado PC)', 'PC', [(n, f'K_{n}' if n in FWD else f'LP_{n}', 0) for n in FWD + BACK])
    ledbank(s, 390, 120, 'LEDs (lado aparelho)', 'DEV', [(n, f'LA_{n}' if n in FWD else f'Q_{n}', 0) for n in FWD + BACK])

    s.text('IDA: PC --> APARELHO (TXD, DTR, RTS)', 230, 45, 2)
    y = 70
    for i in range(0, 3, 2):
        opto(s, 297, y, [(f'K_{n}', f'I_{n}', 'PC', 'DEV') for n in FWD[i:i + 2]]); y += 33.02
    opto(s, 297, y, [(f'K_{n}', f'I_{n}', 'PC', 'DEV') for n in FWD[2:]]) if False else None
    s.text('VOLTA: APARELHO --> PC (RXD, DSR, CTS, DCD, RI)', 230, 175, 2)
    y = 205
    for i in range(0, 5, 2):
        opto(s, 297, y, [(f'Q_{n}', f'V_{n}', 'DEV', 'PC') for n in BACK[i:i + 2]], left_to_right=False); y += 33.02
    bank(s, 370, 70, 'Pull-ups saidas (aparelho)', [('1k', '+5V_DEV', f'I_{n}') for n in FWD])
    bank(s, 235, 300, 'Pull-ups saidas (PC)', [('1k', '+5V_PC', f'V_{n}') for n in BACK])

    s.text('ALIMENTACAO: lados independentes. NUNCA ligar GND_PC com GND_DEV (nem as carcacas dos DB9).', 180, 355, 2)
    j3 = s.part('J3', 'Connector', 'USB_B', 190, 380, 'USB-B 5V (lado PC)', 'Connector_USB:USB_B_OST_USB-B1HSxx_Horizontal')
    s.net(j3, 1, '+5V_PC', 5.08); s.net(j3, 4, 'GND_PC', 5.08); s.nc(j3, 2); s.nc(j3, 3); s.nc(j3, 5)
    j4 = s.part('J4', 'Connector', 'Screw_Terminal_01x02', 420, 380, '5V lado aparelho',
                'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal')
    s.net(j4, 1, '+5V_DEV', 5.08); s.net(j4, 2, 'GND_DEV', 5.08)
    decoupling(s, 40, 405, 'PC', 7)
    decoupling(s, 325, 405, 'DEV', 7)
    flags(s, 260, 390, ['+5V_DEV', 'GND_DEV'])
    s.line((297, 35), (297, 345))
    s.text('BARREIRA DE ISOLAMENTO', 270, 30, 2.5)
    s.text('LADO PC', 150, 25, 4); s.text('LADO APARELHO', 380, 25, 4)
    return s

if __name__ == '__main__':
    out, ver = sys.argv[1], sys.argv[2]
    for nome, fn in (('paralela', paralela), ('serial', serial)):
        s = fn(ver)
        d = f'{out}/{nome}'; os.makedirs(d, exist_ok=True)
        s.save(f'{d}/isolador_{nome}_v{ver}.kicad_sch')
        pro = {"meta": {"filename": f"isolador_{nome}_v{ver}.kicad_pro", "version": 1}, "sheets": [[s.uuid, ""]]}
        json.dump(pro, open(f'{d}/isolador_{nome}_v{ver}.kicad_pro', 'w'), indent=2)
        json.dump(dict(nets=s.nets, parts={r: [p['lib'], p['value']] for r, p in s.parts.items()}), open(f'{d}/.nets.json', 'w'))
        print(nome, {k: v for k, v in s.cnt.items()})
