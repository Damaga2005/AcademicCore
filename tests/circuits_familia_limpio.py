"""Protocolo limpio de CI9-54 aplicado a un Colpitts de la familia muestreada (CI9-53 §4).

Procedimiento (no es una prueba; lo ejecuta una persona, ~15–60 min por circuito):
  umbral:  secante sobre Re λ del shooting (constantes CODATA y de ngspice) frente al Floquet del dominio;
  sigma:   ngspice con uic sobre la órbita exacta + perturbación de 2·10⁻³ en el modo lento, σ de la
           envolvente en CE·(0,99; 1; 1,01), frente a σ del shooting;
  ppc:     σ de ngspice en CE·1,0 con 100/200/400 puntos por ciclo (error de discretización).
Uso: PYTHONPATH=src python tests/circuits_familia_limpio.py {umbral|sigma|ppc} <1|5> [salida.json]
Solo el nº 1 se ha completado (docs/gates/GATE-CIRCUITS-LAB-CI9-55.md); el nº 5 desborda en el Newton.
"""
import math, sys, json, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_shooting as S
import circuits_umbral_lineal_ngspice as U
FAM = {
 1: (dict(l=1.029e-05, c1=1.255e-09, c2=4.685e-09, i=0.001643, rc=725.4), 5.153331776447312e-07),
 2: (dict(l=6.323e-06, c1=1.62e-09, c2=4.746e-09, i=0.000718, rc=1183.0), 5.594063647319389e-08),
 4: (dict(l=1.011e-05, c1=1.153e-09, c2=3.527e-09, i=0.001249, rc=1397.0), 3.185330233197317e-08),
 5: (dict(l=5.397e-06, c1=8.064e-10, c2=3.012e-09, i=0.001279, rc=941.2), 4.452108611214583e-07),
 6: (dict(tipo="pierce", c1=9.509e-11, c2=8.103e-11, i=5.037e-05), 3.594102672105543e-08),
 7: (dict(tipo="pierce", c1=1.24e-10, c2=9.572e-11, i=5.241e-05), 4.562031619121633e-08),
 8: (dict(tipo="pierce", c1=7.996e-11, c2=8.785e-11, i=5.853e-05), 2.609162312561263e-08),
}
NPER = 2000          # periodos de asentamiento; el nº 5 (amplitud grande) necesita más: ver __main__


def per(c):
    if c.get("tipo") == "pierce":
        return 2 * math.pi * math.sqrt(S.LS_X * S.CS_X)
    return 2*math.pi*math.sqrt(c["l"]*c["c1"]*c["c2"]/(c["c1"]+c["c2"]))
def _sis(c, ce, ng):
    if c.get("tipo") == "pierce":
        return S.pierce_em(c1=c["c1"], c2=c["c2"], i=c["i"], ce=ce, ngspice=ng)
    return S.colpitts_em(**c, ce=ce, beta=1e5, ngspice=ng)
def _x0(c, ng):
    if c.get("tipo") == "pierce":
        return S.punto_inicial_pierce(i=c["i"], ngspice=ng)
    return S.punto_inicial_colpitts(i=c["i"], beta=1e5, rc=c["rc"], ngspice=ng)
def periodo_estimado(sis, x, P):
    """Periodo medio entre cruces ascendentes de v_b − ⟨v_b⟩ en 60 periodos lineales más: con una
    amplitud grande el periodo real se aleja del del LC lineal y Newton necesita partir cerca."""
    from scipy.integrate import solve_ivp
    s = solve_ivp(lambda t, y: np.real(sis.g(y)), (0.0, 60 * P), x, method="LSODA", rtol=1e-8,
                  atol=1e-13, dense_output=True)
    tt = np.linspace(0.0, 60 * P, 60 * 400)
    vb = np.array([s.sol(t)[1] for t in tt])
    v = vb - vb.mean()
    k = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
    if len(k) < 5:
        return P
    cruces = tt[k] - v[k] * (tt[k + 1] - tt[k]) / (v[k + 1] - v[k])
    return float((cruces[-1] - cruces[0]) / (len(cruces) - 1))


def orbita(c, ce, ng, ini=None, ce_ini=None):
    P = per(c)
    s = _sis(c, ce, ng)
    if ini is None:
        x0 = _x0(c, ng)
        s0 = _sis(c, ce_ini, ng)
        xa = S.asienta(s0, x0, NPER * P)
        ini = (xa, periodo_estimado(s0, xa, P))
    x, t, phi = S.orbita(s, ini[0], ini[1], escala=np.maximum(np.abs(ini[0]), 1e-3), amortigua=True)
    return (x, t), phi
def sigma(c, ce, ng, ini=None, ce_ini=None):
    ini, phi = orbita(c, ce, ng, ini, ce_ini)
    ex = S.exponentes(phi, ini[1])
    return ini, S.mayor_sin_fase(ex), phi
def umbral(c, um_dom, ng):
    ini = None; a, b = 0.99*um_dom, 1.01*um_dom
    ini, la, _ = sigma(c, a, ng, None, 0.9*um_dom)
    ini, lb, _ = sigma(c, b, ng, ini)
    for _ in range(8):
        if abs(lb.real-la.real) == 0: break
        m = a - la.real*(b-a)/(lb.real-la.real)
        ini, lm, _ = sigma(c, m, ng, ini)
        a, la, b, lb = b, lb, m, lm
        if abs(b/a-1) < 1e-10: break
    return b, lb
def ng_uic_pierce(c, ce, xi, t, ciclos=20000, ppc=100):
    vc, vb, il, vcs, ve = xi
    vy = vc + vcs; vx = vy + S.RS_X * il
    txt = f"""pierce uic
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 10
R1 vcc c 2000
C1 b 0 {c['c1']} ic={vb}
C2 c 0 {c['c2']} ic={vc}
C0 b c {S.C0_X} ic={vb - vc}
LS b x {S.LS_X} ic={il}
RS x y {S.RS_X}
CS y c {S.CS_X} ic={vcs}
RB b 0 1e6
Q1 c b e qn
IE e vee {c['i']}
VEE vee 0 -5
CE e 0 {ce} ic={ve}
.ic v(c)={vc} v(b)={vb} v(e)={ve} v(y)={vy} v(x)={vx}
.options temp=27 tnom=27 reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {t/ppc} {ciclos*t} 0 {t/ppc} uic
.control
run
linearize
wrdata @D@ v(b)
.endc
.end
"""
    m = U.corre(txt); return m[:,0], m[:,1]

def ng_uic(c, ce, xi, t, ciclos=20000, ppc=100):
    if c.get("tipo") == "pierce":
        return ng_uic_pierce(c, ce, xi, t, ciclos, ppc)
    vc, vb, il, vcb, ve = xi
    txt = f"""colpitts uic
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 15
R1 vcc c {c['rc']}
C1 c 0 {c['c1']} ic={vc}
C2 b 0 {c['c2']} ic={vb}
L1 c m {c['l']} ic={il}
CB m b 100e-9 ic={vcb}
RB b 0 1000
Q1 c b e qn
IE e vee {c['i']*(1+1e-5)}
VEE vee 0 -5
CE e 0 {ce} ic={ve}
.ic v(c)={vc} v(b)={vb} v(e)={ve} v(m)={vb+vcb}
.options temp=27 tnom=27 reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {t/ppc} {ciclos*t} 0 {t/ppc} uic
.control
run
linearize
wrdata @D@ v(b)
.endc
.end
"""
    m = U.corre(txt); return m[:,0], m[:,1]
def sigma_ng(c, ce, eps=2e-3):
    ini, lento, phi = sigma(c, ce, True, None, 0.9*ce)
    x, t = ini
    mu, v = np.linalg.eig(phi); sg = np.log(mu.astype(complex))/t
    k = int(np.argmin(np.abs(sg-lento)))
    d = np.real(v[:, k]); esc = np.maximum(np.abs(x), 1e-3)
    d = d/np.max(np.abs(d/esc))*eps
    tt, vb = ng_uic(c, ce, x+d, t)
    f = U.frecuencia(tt[-len(tt)//4:], vb[-len(vb)//4:])
    e = U.envolvente(tt, vb, f)
    s, fe, res = U.ajusta((np.arange(len(e))/f)[::5], e[::5], lento.imag/(2*math.pi))
    return lento, s, fe, res
def ppc(c, um, ppcs=(100, 200, 400)):
    b, _ = umbral(c, um, True)
    for n in ppcs:
        ini, lento, phi = sigma(c, b, True, None, 0.9 * b)
        x, t = ini
        mu, v = np.linalg.eig(phi); sg = np.log(mu.astype(complex)) / t
        k = int(np.argmin(np.abs(sg - lento))); d = np.real(v[:, k]); esc = np.maximum(np.abs(x), 1e-3)
        d = d / np.max(np.abs(d / esc)) * 2e-3
        tt, vb = ng_uic(c, b, x + d, t, ppc=n)
        f = U.frecuencia(tt[-len(tt) // 4:], vb[-len(vb) // 4:]); e = U.envolvente(tt, vb, f)
        s, fe, res = U.ajusta((np.arange(len(e)) / f)[::5], e[::5], lento.imag / (2 * math.pi))
        print("ppc", n, "sigma_ng", s, "sigma_shooting", lento.real, "f", fe, "res", res, flush=True)

def barrido(c, um, ppc_=400, ks=(0.98, 0.99, 1.01, 1.02)):
    """σ de ngspice − σ del shooting en varios CE alrededor del umbral (ngspice a `ppc_` puntos por ciclo).
    Si la diferencia es ~constante, el umbral de ngspice se desplaza en `−dif/pendiente`."""
    b, _ = umbral(c, um, True); filas = []
    for k in ks:
        ini, lento, phi = sigma(c, k * b, True, None, 0.9 * b)
        x, t = ini
        mu, v = np.linalg.eig(phi); sg = np.log(mu.astype(complex)) / t
        j = int(np.argmin(np.abs(sg - lento))); d = np.real(v[:, j]); esc = np.maximum(np.abs(x), 1e-3)
        d = d / np.max(np.abs(d / esc)) * 2e-3
        tt, vb = ng_uic(c, k * b, x + d, t, ppc=ppc_)
        f = U.frecuencia(tt[-len(tt) // 4:], vb[-len(vb) // 4:]); e = U.envolvente(tt, vb, f)
        s_, fe, res = U.ajusta((np.arange(len(e)) / f)[::5], e[::5], lento.imag / (2 * math.pi))
        filas.append((k, float(lento.real), float(s_), float(s_ - lento.real), float(res)))
        print("barrido", filas[-1], flush=True)
    return b, filas


if __name__ == "__main__":
    modo, idx = sys.argv[1], int(sys.argv[2]); c, um = FAM[idx]
    NPER = {5: 12000, 6: 12000, 7: 12000, 8: 12000}.get(idx, NPER)
    if modo == "ppc":
        ppc(c, um)
    elif modo == "barrido":
        b, filas = barrido(c, um)
        ks = np.array([f[0] for f in filas]); sh = np.array([f[1] for f in filas]); dif = np.array([f[3] for f in filas])
        pend = np.polyfit(ks, sh, 1)[0]
        print("umbral ngspice-ctes", b, "pendiente (1/s por unidad relativa)", pend, "dif media", dif.mean(),
              "desplazamiento relativo del umbral de ngspice", -dif.mean() / pend, "dispersion", dif.std(), flush=True)
    else:
        out = {"idx": idx}
        b, lb = umbral(c, um, False)
        out.update(umbral_shooting_codata=b, dominio=um, dom_sobre_shooting_menos_1=um / b - 1,
                   f_env_shooting_Hz=lb.imag / (2 * math.pi))
        print(json.dumps(out), flush=True)
        bn, _ = umbral(c, um, True); out["umbral_shooting_ngspice_ctes"] = bn
        print("umbral con constantes de ngspice:", bn, flush=True)
        if modo == "sigma":
            for k in (0.99, 1.0, 1.01):
                lento, s, fe, res = sigma_ng(c, k * bn)
                out[f"k{k}"] = dict(shooting=float(lento.real), ngspice=float(s), f_shoot=float(lento.imag / (2 * math.pi)), f_ng=float(fe), res=float(res))
                print(k, out[f"k{k}"], flush=True)
        if len(sys.argv) > 3:
            json.dump(out, open(sys.argv[3], "w", encoding="utf-8"), indent=1)
