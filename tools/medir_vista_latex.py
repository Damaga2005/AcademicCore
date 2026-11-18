# SPDX-License-Identifier: MIT
"""Fase 2: mide el coste diferido de la primera vista LaTeX (crear, primer y segundo render, RSS).

Uso: QT_QPA_PLATFORM=offscreen PYTHONPATH=src python tools/medir_vista_latex.py
(como root añadir QTWEBENGINE_DISABLE_SANDBOX=1). Solo mide; no es un gate."""
import os, sys, time, subprocess
from academic_core.ui import latex_view as LV
LV.prepara_aplicacion()
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
app = QApplication(sys.argv)
from academic_core.domain.circuits.mathlab.trace import Step, REGLA
def rss_arbol():
    pid=os.getpid(); out=subprocess.run(["ps","-o","pid=,ppid=,rss=,comm=","-e"],capture_output=True,text=True).stdout.split("\n")
    filas=[l.split(None,3) for l in out if l.strip()]
    hijos={}; 
    for p,pp,r,c in filas: hijos.setdefault(pp,[]).append((p,int(r),c))
    tot=0; pila=[str(pid)]; propio=0; n=0
    for p,pp,r,c in filas:
        if p==str(pid): propio=int(r)
    while pila:
        x=pila.pop()
        for p,r,c in hijos.get(x,[]): tot+=r; n+=1; pila.append(p)
    return propio, tot, n
r0=rss_arbol()
pasos=[Step(i,REGLA,"r",f"paso {i}",latex=r"\int_0^{%d} x^2\,dx = \frac{%d^3}{3}"%(i,i)) for i in range(50)]
t0=time.perf_counter()
v=LV.LatexStepsView(); t1=time.perf_counter()
v.resize(640,480); v.show()
def fin(ok,err):
    t2=time.perf_counter(); r1=rss_arbol()
    print(f"crear_vista={1000*(t1-t0):.0f} ms  primer_render(50 fórmulas)={1000*(t2-t1):.0f} ms  ok={ok} err={err}")
    print(f"RSS proceso: {r0[0]//1024}→{r1[0]//1024} MB; procesos hijos: {r0[2]}→{r1[2]}, RSS hijos {r0[1]//1024}→{r1[1]//1024} MB")
    t3=time.perf_counter()
    def fin2(ok2,err2):
        print(f"segundo_render={1000*(time.perf_counter()-t3):.0f} ms"); app.quit()
    v.renderizado.disconnect(); v.renderizado.connect(fin2); v.set_pasos(pasos[::-1])
v.renderizado.connect(fin); v.set_pasos(pasos)
QTimer.singleShot(60000, app.quit); app.exec()
