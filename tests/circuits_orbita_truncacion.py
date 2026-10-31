"""Error de la órbita del balance armónico GP (K armónicos) frente al shooting: evidencia, no cota.

Colpitts A de CI9-54 en régimen (CE = 0,2 µF, estable). El shooting (`circuits_shooting.colpitts_gp`,
Radau 10⁻¹¹, constantes CODATA) da la forma de onda de v_b − v_e exterior en un periodo; se descompone en 24
armónicos y cada serie se alinea por la fase de su propia fundamental (el dominio no fija la fase 0 en la
tensión exterior: una diferencia pura de desplazamiento temporal crece como n·φ). Se comparan frecuencia,
fundamental, módulo de cada armónico y el máximo de la diferencia de la forma de onda AC.

Uso: ``PYTHONPATH=src python tests/circuits_orbita_truncacion.py 3 4 6 8 12`` (≈ 5 min).
No es una prueba y no acota la truncación: mide un caso (docs/gates/GATE-CIRCUITS-LAB-CI9-56.md).
"""
import sys, math, json, time, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_shooting as S
from scipy.integrate import solve_ivp
from academic_core.domain.engineering.circuits import osciladores_rf_gp as G
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts
c = dict(l=10e-6, c1=1e-9, c2=4e-9, rc=1000.0, i=1e-3, beta=150.0)
par = dict(is_=1e-15, tf=0.8e-9, cje=10e-12, cjc=4e-12, rb=50.0, rbm=5.0, irb=5e-5)
vcb = "14.00666666666667"; CE = 2e-7
per = 2*math.pi*math.sqrt(c["l"]*c["c1"]*c["c2"]/(c["c1"]+c["c2"]))
sis = S.colpitts_gp(**c, ce=CE, par=par, ngspice=False)
t0 = time.time()
x = S.asienta(sis, S.punto_inicial_colpitts_gp(i=c["i"], beta=c["beta"], rc=c["rc"], par=par, ngspice=False), 800*per)
x, T, phi = S.orbita(sis, x, per, escala=np.maximum(np.abs(x), 1e-3), tol=1e-8, metodo="Radau", rtol=1e-10, atol=1e-14)
print("shooting listo", round(time.time()-t0), "s; T", T, "f", 1/T, flush=True)
sol = solve_ivp(lambda t, y: np.real(sis.g(y)), (0, T), x, method="Radau", rtol=1e-11, atol=1e-14, dense_output=True)
M = 1024; th = np.arange(M)/M
w = np.array([sol.sol(k*T/M) for k in range(M)])
vbe_sh = w[:, 1] - w[:, 4]                      # vb - ve exteriores
X = np.fft.rfft(vbe_sh)/M*2
ph = np.angle(X[1])                             # el dominio fija fase 0 en la fundamental
out = {"f_shooting": 1/T, "V1_shooting": float(abs(X[1])), "shooting_s": round(time.time()-t0)}
Xs = {n: X[n]*np.exp(-1j*n*ph) for n in range(1, 25)}   # desfase para fundamental real
with con_precision():
    osc = disena_colpitts(repr(c["l"]), repr(c["c1"]), repr(c["c2"]))
for K in [int(a) for a in sys.argv[1:]]:
    t1 = time.time()
    a = G.balance_gummel_poon(osc, repr(c["rc"]), repr(c["i"]), modelo=G.ModeloGP(vcb=vcb, **{k: repr(v) for k, v in par.items()}),
                              beta=repr(c["beta"]), r_base="1000", cb="100e-9", ce=repr(CE), armonicos=K, puntos=max(128, 8*K+16))
    ok = all(o for _t, o, _d in a.verificacion)
    Vn = [complex(float(z.re), float(z.im)) if hasattr(z, "re") else complex(z) for z in a.vbe_exterior]
    phd = np.angle(Vn[0]); Vn = [v*np.exp(-1j*(n+1)*phd) for n, v in enumerate(Vn)]   # fundamental real también en el dominio
    err_n = [abs(Vn[n-1] - Xs[n]) for n in range(1, len(Vn)+1)]
    err_conj = [abs(np.conj(Vn[n-1]) - Xs[n]) for n in range(1, len(Vn)+1)]
    mag = [(n, abs(Vn[n-1]), abs(Xs[n]), abs(Vn[n-1])/abs(Xs[n])-1, float(np.angle(Vn[n-1]/Xs[n]))) for n in range(1, min(6, len(Vn)+1))]
    print("  |Vn| dominio, |Xn| shooting, rel, fase(dom/sh):", [tuple(round(float(v), 6) for v in m) for m in mag], flush=True)
    print("  err con la convención directa:", [round(float(e), 6) for e in err_n[:5]], " con la conjugada:", [round(float(e), 6) for e in err_conj[:5]], flush=True)
    # forma de onda AC reconstruida frente al shooting (L∞ sobre el ciclo)
    t_ = np.arange(M)/M*2*math.pi
    dom = sum((Vn[n-1]*np.exp(1j*n*t_)).real for n in range(1, len(Vn)+1))
    sh = sum((Xs[n]*np.exp(1j*n*t_)).real for n in range(1, 25))
    linf = float(np.max(np.abs(dom - sh)))
    out[f"K{K}"] = dict(verificacion_ok=ok, f_dom=float(a.f), V1_dom=float(abs(Vn[0])),
                        err_f_rel=float(a.f)/(1/T)-1, err_V1_rel=abs(Vn[0])/abs(X[1])-1,
                        err_armonicos_abs=[float(e) for e in err_n[:6]], linf_ac_V=linf,
                        linf_sobre_V1=linf/float(abs(X[1])), s=round(time.time()-t1))
    print("K", K, out[f"K{K}"], flush=True)
print(json.dumps(out, default=float))
