"""Umbral de squegging del Hartley con Gummel–Poon por shooting (oráculo independiente del dominio).

Netlist de `circuits_gp_ngspice`/ngspice (que aborta con este `.model`); el shooting no usa el dominio.
Secante sobre Re λ de la monodromía entre 0,99 y 1,01 veces el umbral del dominio (K = 12).
Uso: PYTHONPATH=src python tests/circuits_hartley_gp_umbral.py [salida.json]   (≈ horas)
"""
import sys, json, math, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_shooting as S
import circuits_umbral_lineal_ngspice as U
import circuits_familia_limpio as F
PAR = dict(is_=1e-15, tf=0.8e-9, cje=10e-12, cjc=4e-12, rb=50.0, rbm=5.0, irb=5e-5)
DOM = 8.6645377566175399e-9
P = 1 / U.F0_HARTLEY
NPER = 3000

def sis_(ce, ng):
    return S.hartley_gp(ce=ce, i=1e-4, beta=1e5, par=PAR, ngspice=ng)

def orbita(ce, ng, ini=None, ce_ini=None):
    if ini is None:
        s0 = sis_(ce_ini or ce, ng)
        x0 = S.punto_inicial_hartley_gp(i=1e-4, beta=1e5, par=PAR, ngspice=ng)
        xa = S.asienta(s0, x0, NPER * P)
        ini = (xa, F.periodo_estimado(s0, xa, P))
    s = sis_(ce, ng)
    x, t, phi = S.orbita(s, ini[0], ini[1], escala=np.maximum(np.abs(ini[0]), 1e-3), amortigua=True,
                         metodo="Radau", rtol=1e-10, atol=1e-14)
    return (x, t), phi

def sigma(ce, ng, ini=None, ce_ini=None):
    ini, phi = orbita(ce, ng, ini, ce_ini)
    return ini, S.mayor_sin_fase(S.exponentes(phi, ini[1])), phi

if __name__ == "__main__":
    ng = False; out = {}
    t0 = time.time()
    a, b = 0.99 * DOM, 1.01 * DOM
    ini, la, _ = sigma(a, ng, None, 0.9 * DOM); print("a", a, la, round(time.time() - t0), flush=True)
    ini, lb, _ = sigma(b, ng, ini); print("b", b, lb, round(time.time() - t0), flush=True)
    for _ in range(8):
        if lb.real == la.real: break
        m = a - la.real * (b - a) / (lb.real - la.real)
        ini, lm, _ = sigma(m, ng, ini); print("m", m, lm, round(time.time() - t0), flush=True)
        a, la, b, lb = b, lb, m, lm
        if abs(b / a - 1) < 1e-9: break
    out.update(umbral_shooting=b, dominio=DOM, dom_sobre_shooting_menos_1=DOM / b - 1,
               f_env_Hz=lb.imag / (2 * math.pi), periodo=ini[1], s=round(time.time() - t0))
    print(json.dumps(out), flush=True)
    if len(sys.argv) > 1: json.dump(out, open(sys.argv[1], "w"), indent=1)
