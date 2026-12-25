#!/usr/bin/env python3
"""Simula a logica a partir da netlist exportada pelo KiCad. Uso: verifica.py PASTA"""
import sys, re, itertools, random
from gera_esquemas_v1_03 import parse
def carrega(p):
    t = parse(open(p).read())
    sec = {e[0]: e for e in t if isinstance(e, list)}
    val = {}
    for c in sec['components'][1:]:
        d = {e[0]: e for e in c if isinstance(e, list)}
        val[d['ref'][1].strip('"')] = d['value'][1].strip('"')
    pin = {}
    for n in sec['nets'][1:]:
        d = [e for e in n if isinstance(e, list)]
        nome = [e for e in d if e[0] == 'name'][0][1].strip('"').removeprefix('/')
        for e in d:
            if e[0] == 'node':
                k = {x[0]: x[1].strip('"') for x in e if isinstance(x, list)}
                pin[(k['ref'], k['pin'])] = nome
    return val, pin

def simula(val, pin, forca):
    """forca = {rede: 0/1} imposta por fontes externas. Devolve o estado de todas as redes."""
    net = lambda r, p: pin.get((r, str(p)))
    R = [(net(r, 1), net(r, 2), val[r]) for r in val if r.startswith('R')]
    v = {}
    for _ in range(60):
        drv = {}
        def out(n, b):
            if n: drv.setdefault(n, []).append(b)
        for n, b in forca.items(): out(n, b)
        for n in set(pin.values()):
            if n.startswith('+5V'): out(n, 1)
            if n.startswith('GND'): out(n, 0)
        g = lambda r, p: v.get(net(r, p), 1)
        for r, m in val.items():
            if m == '74HCT541':
                if not g(r, 1) and not g(r, 19):
                    for i in range(8): out(net(r, 18 - i), g(r, 2 + i))
            elif m == '74HCT00':
                for a, b, y in ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)):
                    out(net(r, y), int(not (g(r, a) and g(r, b))))
            elif m == 'MAX232':
                for i, o in ((13, 12), (8, 9), (11, 14), (10, 7)):
                    if net(r, o): out(net(r, o), 1 - v.get(net(r, i), 0 if i in (13, 8) else 1))
            elif m == 'HCPL-2630':
                for an, ca, o in ((1, 2, 7), (4, 3, 6)):
                    if net(r, o) is None or net(r, an) is None: continue
                    # anodo vai a +5V por resistor; LED aceso se catodo em 0
                    alim = any({a, b} == {net(r, an), x} for a, b, _ in R for x in (a, b) if x.startswith('+5V'))
                    if alim and v.get(net(r, ca), 1) == 0: out(net(r, o), 0)
        novo = {n: min(l) if len(set(l)) == 1 else None for n, l in drv.items()}
        # redes sem acionador direto: propagam por resistores (serie primeiro, depois pull-up)
        for _ in range(3):
            for a, b, rv in sorted(R, key=lambda x: x[2] != '100'):
                for x, y in ((a, b), (b, a)):
                    if x not in novo and y in novo and not x.startswith(('+5V', 'GND', 'A_K', 'A_Q', 'A_A')):
                        novo[x] = novo[y]
        conf = [n for n, b in novo.items() if b is None]
        for n in conf:  # fonte externa / saida forte vence; registra
            novo[n] = min(drv[n])
        if novo == v: return v, conf
        v = novo
    raise SystemExit('nao estabilizou ' + str(forca))

D = [f'D{i}' for i in range(8)]
C = ['nSTROBE', 'nAUTOFD', 'nINIT', 'nSELIN']
S = ['nACK', 'BUSY', 'PE', 'SELECT', 'nERROR']
def leds(val, pin, v):
    """nome do LED + lado -> aceso?"""
    r = {}
    for ref, nome in val.items():
        if ref.startswith('D'):
            an, ca = pin[(ref, '2')], pin[(ref, '1')]
            r[(nome, an.split('_')[1])] = v.get(an) == 1 and v.get(ca) == 0
    return r

ATIVO = dict(nSTROBE=0, nAUTOFD=0, nINIT=0, nSELIN=0, nACK=0, BUSY=1, PE=1, SELECT=1, nERROR=0, **{f'D{i}': 1 for i in range(8)})

def paralela(base):
    val, pin = carrega(f'{base}/paralela/isolador_paralela_v1.03.net')
    jp = lambda n: {'SPP': '+5V_PC', 'EPP': 'nOE_EPP', 'ECP': 'P_nINIT', 'SEL': 'P_nSELIN', 'AFD': 'P_nAUTOFD'}[n]
    jref = 'JP1'; erros = 0; casos = 0
    random.seed(1)
    for modo, pino in (('SPP', 1), ('EPP', 3), ('ECP', 5), ('SEL', 7), ('AFD', 9)):
        # o jumper une o pino impar ao nOE_REV
        src = pin[(jref, str(pino))]
        p2 = {k: (src if n == 'nOE_REV' else n) for k, n in pin.items()}
        for ctl in itertools.product((0, 1), repeat=4):
            c = dict(zip(C, ctl))
            rev = dict(SPP=0, EPP=int(c['nSTROBE'] and not (c['nAUTOFD'] and c['nSELIN'])), ECP=int(not c['nINIT']), SEL=int(not c['nSELIN']), AFD=int(not c['nAUTOFD']))[modo]
            for _ in range(16):
                d = [random.randint(0, 1) for _ in D]; st = [random.randint(0, 1) for _ in S]
                f = {f'P_{k}': x for k, x in c.items()}
                f.update({f'A_{k}': x for k, x in zip(S, st)})
                f.update({(f'A_{k}' if rev else f'P_{k}'): x for k, x in zip(D, d)})
                v, conf = simula(val, p2, f)
                casos += 1
                ok = all(v[f'A_{k}'] == c[k] for k in C) and all(v[f'P_{k}'] == x for k, x in zip(S, st))
                ok &= all(v[f'{"P" if rev else "A"}_{k}'] == x for k, x in zip(D, d)) and not conf
                L = leds(val, pin, v)
                assert len(L) == 34
                ok &= all(on == (v[f'{"P" if lado == "PC" else "A"}_{n}'] == ATIVO[n]) for (n, lado), on in L.items())
                erros += not ok
    print(f'paralela: {casos} casos, {erros} erros')
    return erros

def serial(base):
    val, pin = carrega(f'{base}/serial/isolador_serial_v1.03.net')
    F = ['TXD', 'DTR', 'RTS']; B = ['RXD', 'DSR', 'CTS', 'DCD', 'RI']
    erros = 0
    for bits in itertools.product((0, 1), repeat=8):
        f = {f'P_{k}': x for k, x in zip(F, bits[:3])}
        f.update({f'A_{k}': x for k, x in zip(B, bits[3:])})
        v, conf = simula(val, pin, f)
        ok = all(v[f'A_{k}'] == x for k, x in zip(F, bits[:3])) and all(v[f'P_{k}'] == x for k, x in zip(B, bits[3:])) and not conf
        L = leds(val, pin, v)
        assert len(L) == 16
        # na simulacao, 1 no DB9 = tensao positiva = sinal ativo
        ok &= all(on == (dict(zip(F + B, bits))[n] == 1) for (n, lado), on in L.items())
        erros += not ok
    print(f'serial: 256 casos, {erros} erros')
    return erros

def soltos(base):
    for n in ('paralela', 'serial'):
        val, pin = carrega(f'{base}/{n}/isolador_{n}_v1.03.net')
        cont = {}
        for k, x in pin.items():
            if not x.startswith('unconnected'): cont.setdefault(x, []).append(k)
        ruins = {x: l for x, l in cont.items() if len(l) < 2 and not x.startswith('STB')}
        mistura = [r for r in val if r[0] in 'RCUD' and val[r] != 'HCPL-2630' and r[0] != 'D' and len({x.split('_')[-1] for (a, p), x in pin.items() if a == r and x.startswith(('+5V', 'GND'))}) > 1]
        print(n, 'redes com 1 pino:', ruins or 'nenhuma', '| componente nos dois lados:', mistura or 'nenhum')

if __name__ == '__main__':
    soltos(sys.argv[1]); sys.exit(paralela(sys.argv[1]) + serial(sys.argv[1]) > 0)
