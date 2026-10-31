"""Umbral de squegging del Colpitts A con GP y XTF/ITF por shooting (CI9-58 §6).

Colpitts base de `test_circuits_ci9_53_gp` (L 10 µH, C1 1 nF, C2 4 nF, R 1 kΩ, 1 mA, β 100; IS 1e-15, TF 0,4 ns,
CJE 20 pF, CJC 8 pF, RB 100, RBM 10, IRB 100 µA) con XTF/ITF. Secante sobre Re λ de la monodromía alrededor del umbral del
dominio.  Uso: PYTHONPATH=src python tests/circuits_xtf_umbral.py <CE_dominio> <xtf|-> <itf|-> [salida.json]
"""
import sys, json, math, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_shooting as S
import circuits_familia_limpio as F
C = dict(l=10e-6, c1=1e-9, c2=4e-9, rc=1000.0, i=1e-3, beta=100.0)
PAR = dict(is_=1e-15, tf=0.4e-9, cje=20e-12, cjc=8e-12, rb=100.0, rbm=10.0, irb=1e-4)
P = 2 * math.pi * math.sqrt(C["l"] * C["c1"] * C["c2"] / (C["c1"] + C["c2"]))
NPER = 3000

def orbita(par, ce, ng, ini=None, ce_ini=None):
    if ini is None:
        s0 = S.colpitts_gp(**C, ce=ce_ini or ce, par=par, ngspice=ng)
        xa = S.asienta(s0, S.punto_inicial_colpitts_gp(i=C["i"], beta=C["beta"], rc=C["rc"], par=par, ngspice=ng), NPER * P)
        ini = (xa, F.periodo_estimado(s0, xa, P))
    x, t, phi = S.orbita(S.colpitts_gp(**C, ce=ce, par=par, ngspice=ng), ini[0], ini[1],
                         escala=np.maximum(np.abs(ini[0]), 1e-3), amortigua=True,
                         metodo="Radau", rtol=1e-10, atol=1e-14)
    return (x, t), phi

def sigma(par, ce, ng, ini=None, ce_ini=None):
    ini, phi = orbita(par, ce, ng, ini, ce_ini)
    return ini, S.mayor_sin_fase(S.exponentes(phi, ini[1])), phi

if __name__ == "__main__":
    dom = float(sys.argv[1]); par = dict(PAR)
    if sys.argv[2] != "-": par["xtf"] = float(sys.argv[2])
    if sys.argv[3] != "-": par["itf"] = float(sys.argv[3])
    ng = False; t0 = time.time()
    a, b = 0.99 * dom, 1.01 * dom
    ini, la, _ = sigma(par, a, ng, None, 0.9 * dom); print("a", a, la, round(time.time() - t0), flush=True)
    ini, lb, _ = sigma(par, b, ng, ini); print("b", b, lb, round(time.time() - t0), flush=True)
    for _ in range(8):
        if lb.real == la.real: break
        m = a - la.real * (b - a) / (lb.real - la.real)
        ini, lm, _ = sigma(par, m, ng, ini); print("m", m, lm, round(time.time() - t0), flush=True)
        a, la, b, lb = b, lb, m, lm
        if abs(b / a - 1) < 1e-9: break
    out = dict(par=par, umbral_shooting=b, dominio=dom, dom_sobre_shooting_menos_1=dom / b - 1,
               f_env_Hz=lb.imag / (2 * math.pi), s=round(time.time() - t0))
    print(json.dumps(out), flush=True)
    if len(sys.argv) > 4: json.dump(out, open(sys.argv[4], "w"), indent=1)
