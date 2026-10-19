# -*- coding: utf-8 -*-
"""Rendu des corrections v2 (1re impression) : coupe zoomée côté cosses (v1 vs v2) et cadre
vu côté bafflre (poche de collerette). Sortie : renders/revD_v2_corrections.png"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from airpath_check import load_stl
A = os.path.join(HERE, "archive_v1_imprime")
mod1, frm1 = load_stl(os.path.join(A, "ND91_revD_module.stl")), load_stl(os.path.join(A, "ND91_revD_frame.stl"))
mod2, frm2 = load_stl(os.path.join(HERE, "ND91_revD_module.stl")), load_stl(os.path.join(HERE, "ND91_revD_frame.stl"))
drv = load_stl(os.path.join(HERE, "..", "..", "ND91-8_and_-4_3D_FIles", "ND91-8 and -4.stl")) + np.array([80.0, 146.0, 65.0])

def section(T, ax_i, v, keep):
    segs = []
    d = T[:, :, ax_i] - v
    for tri, dd in zip(T, d):
        if (dd > 0).all() or (dd < 0).all():
            continue
        pts = [tri[i] + dd[i] / (dd[i] - dd[j]) * (tri[j] - tri[i]) for i, j in ((0, 1), (1, 2), (2, 0)) if dd[i] * dd[j] < 0]
        if len(pts) == 2:
            segs.append([(p[keep[0]], p[keep[1]]) for p in pts])
    return segs

fig = plt.figure(figsize=(19, 6.8))
# (a) section x = 80 through the terminal block (top, +z)
ax = fig.add_subplot(1, 3, 1)
ax.add_collection(LineCollection(section(drv, 0, 80.01, (1, 2)), colors="0.55", linewidths=0.7))
ax.add_collection(LineCollection(section(mod1, 0, 80.01, (1, 2)), colors="tab:red", linewidths=1.6, linestyles="--"))
ax.add_collection(LineCollection(section(mod2, 0, 80.01, (1, 2)), colors="k", linewidths=1.6))
ax.add_collection(LineCollection(section(frm1, 0, 80.01, (1, 2)), colors="tab:orange", linewidths=1.4, linestyles="--"))
ax.add_collection(LineCollection(section(frm2, 0, 80.01, (1, 2)), colors="tab:blue", linewidths=1.6))
ax.annotate("bloc de cosses du HP", xy=(139.5, 104.5), xytext=(118, 92), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.annotate("v1 : arête qui bute\ncontre les cosses", xy=(138.2, 104.3), xytext=(122, 117), color="tab:red",
            arrowprops=dict(arrowstyle="->", color="tab:red"), fontsize=9)
ax.annotate("v2 : chanfrein 45° × 5 mm", xy=(141, 106.5), xytext=(143, 121), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.annotate("collerette", xy=(146.5, 105), xytext=(150, 96), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.set_xlim(115, 162); ax.set_ylim(88, 126); ax.set_aspect("equal"); ax.grid(alpha=0.25)
ax.set_xlabel("y (mm) — face d'appui du HP à 146"); ax.set_ylabel("z (mm)")
ax.set_title("Coupe dans l'axe, côté cosses\nrouge pointillé = v1 imprimée, noir = v2, gris = HP")
# (b) frame cut just above the baffle face (y = 146.5): flange outline vs frame
ax = fig.add_subplot(1, 3, 2)
ax.add_collection(LineCollection(section(frm1, 1, 146.5, (0, 2)), colors="tab:orange", linewidths=1.3, linestyles="--"))
ax.add_collection(LineCollection(section(frm2, 1, 146.5, (0, 2)), colors="tab:blue", linewidths=1.6))
ax.add_collection(LineCollection(section(drv, 1, 146.5, (0, 2)), colors="k", linewidths=1.0))
ax.text(80, 65, "HP", ha="center", fontsize=12)
ax.annotate("pointe de collerette :\nsous le cadre v1", xy=(121, 104), xytext=(92, 117), color="tab:orange",
            arrowprops=dict(arrowstyle="->", color="tab:orange"), fontsize=9)
ax.set_xlim(5, 155); ax.set_ylim(8, 122); ax.set_aspect("equal"); ax.grid(alpha=0.25)
ax.set_xlabel("x (mm)"); ax.set_ylabel("z (mm)")
ax.set_title("Cadre coupé à 0,5 mm au-dessus du bafflre\norange pointillé = v1, bleu = v2 (poche + 2,5 mm de jeu), noir = collerette")
# (c) 3D frame v2, baffle side
ax = fig.add_subplot(1, 3, 3, projection="3d")
L = np.array([0.3, -0.8, 0.5]); L /= np.linalg.norm(L)
n = np.cross(frm2[:, 1] - frm2[:, 0], frm2[:, 2] - frm2[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
k = 0.35 + 0.65 * np.abs(n @ L)
ax.add_collection3d(Poly3DCollection(frm2, facecolors=np.clip(np.outer(k, (0.55, 0.72, 0.95)), 0, 1), edgecolor="none"))
ax.set_xlim(8, 152); ax.set_ylim(130, 172); ax.set_zlim(10, 117); ax.set_box_aspect((144, 42, 107))
ax.view_init(elev=28, azim=-125); ax.set_axis_off()
ax.set_title("Cadre v2, face côté bafflre\n(poche de collerette 1,6 mm, imprimée sur le dessus)")
fig.tight_layout(); fig.savefig(os.path.join(HERE, "renders", "revD_v2_corrections.png"), dpi=110)
print("ok")
