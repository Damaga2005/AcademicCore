"""σ de ngspice (`.model` GP con XTF/ITF) frente al shooting en el Colpitts base, CE = k·umbral del shooting (CI9-58 §6).

Uso: PYTHONPATH=src python tests/circuits_xtf_ngspice.py <umbral_shooting> <xtf|-> <itf|-> <ppc> <k>...
"""
import sys, math, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_shooting as S, circuits_umbral_lineal_ngspice as U, circuits_gp_ngspice as N
import circuits_xtf_umbral as X

def ng(par, ce, xi, t, ciclos=20000, ppc=100):
    vc, vb, il, vcb, ve, vbi = xi
    c = X.C; pars = {k: repr(v) for k, v in par.items()}
    txt = f"""colpitts gp xtf uic
.model {N.modelo(pars, c['beta'])}
VCC vcc 0 15
R1 vcc c {c['rc']}
C1 c 0 {c['c1']} ic={vc}
C2 b 0 {c['c2']} ic={vb}
L1 c m {c['l']} ic={il}
CB m b 100e-9 ic={vcb}
RB b 0 1000
Q1 c b e qn
IE e vee {c['i'] * (1 + 1 / c['beta'])}
VEE vee 0 -5
CE e 0 {ce} ic={ve}
.ic v(c)={vc} v(b)={vb} v(e)={ve} v(m)={vb + vcb}
.options temp=27 tnom=27 reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {t/ppc} {ciclos*t} 0 {t/ppc} uic
.control
run
linearize
wrdata @D@ v(b)
.endc
.end
"""
    m = U.corre(txt); return m[:, 0], m[:, 1]

if __name__ == "__main__":
    um = float(sys.argv[1]); par = dict(X.PAR)
    if sys.argv[2] != "-": par["xtf"] = float(sys.argv[2])
    if sys.argv[3] != "-": par["itf"] = float(sys.argv[3])
    n = int(sys.argv[4])
    for k in [float(a) for a in sys.argv[5:]]:
        ini, lento, phi = X.sigma(par, k * um, False, None, 0.9 * um)
        x, t = ini
        mu, v = np.linalg.eig(phi); sg = np.log(mu.astype(complex)) / t
        j = int(np.argmin(np.abs(sg - lento))); d = np.real(v[:, j]); esc = np.maximum(np.abs(x), 1e-3)
        d = d / np.max(np.abs(d / esc)) * 2e-3
        tt, vb = ng(par, k * um, x + d, t, ppc=n)
        f = U.frecuencia(tt[-len(tt) // 4:], vb[-len(vb) // 4:]); e = U.envolvente(tt, vb, f)
        s_, fe, res = U.ajusta((np.arange(len(e)) / f)[::5], e[::5], lento.imag / (2 * math.pi))
        print("k", k, "sigma_shooting", lento.real, "sigma_ngspice", s_, "dif", s_ - lento.real, "f", fe, "res", res, flush=True)
