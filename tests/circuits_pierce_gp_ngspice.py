"""σ de ngspice (modelo GP completo) frente al shooting en el Pierce con GP, CE = k·umbral del shooting.

ngspice con `uic` sobre la órbita del shooting (la base interna no tiene `ic`: el arranque asienta en
pocos ciclos) + perturbación en el modo lento, envolvente y ajuste como en CI9-54.
Uso: PYTHONPATH=src python tests/circuits_pierce_gp_ngspice.py <umbral_shooting> <ppc> <k>...
"""
import sys, math, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_shooting as S, circuits_umbral_lineal_ngspice as U, circuits_gp_ngspice as N
import circuits_pierce_gp_umbral as P
PARS = {k: repr(v) for k, v in P.PAR.items()}

def ng(ce, xi, t, ciclos=20000, ppc=100):
    vc, vb, il, vcs, ve, vbi = xi
    vy = vc + vcs; vx = vy + S.RS_X * il
    txt = f"""pierce gp uic
.model {N.modelo(PARS, 1e5)}
VCC vcc 0 10
R1 vcc c 2000
C1 b 0 {P.C1} ic={vb}
C2 c 0 {P.C2} ic={vc}
C0 b c {S.C0_X} ic={vb - vc}
LS b x {S.LS_X} ic={il}
RS x y {S.RS_X}
CS y c {S.CS_X} ic={vcs}
RB b 0 1e6
Q1 c b e qn
IE e vee {P.I}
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
    m = U.corre(txt); return m[:, 0], m[:, 1]

if __name__ == "__main__":
    um, n = float(sys.argv[1]), int(sys.argv[2])
    for k in [float(a) for a in sys.argv[3:]]:
        ini, lento, phi = P.sigma(k * um, False, None, 0.9 * um)
        x, t = ini
        mu, v = np.linalg.eig(phi); sg = np.log(mu.astype(complex)) / t
        j = int(np.argmin(np.abs(sg - lento))); d = np.real(v[:, j]); esc = np.maximum(np.abs(x), 1e-3)
        d = d / np.max(np.abs(d / esc)) * 2e-3
        tt, vb = ng(k * um, x + d, t, ppc=n)
        f = U.frecuencia(tt[-len(tt) // 4:], vb[-len(vb) // 4:]); e = U.envolvente(tt, vb, f)
        s_, fe, res = U.ajusta((np.arange(len(e)) / f)[::5], e[::5], lento.imag / (2 * math.pi))
        print("k", k, "sigma_shooting", lento.real, "sigma_ngspice", s_, "dif", s_ - lento.real, "f", fe, "res", res, flush=True)
