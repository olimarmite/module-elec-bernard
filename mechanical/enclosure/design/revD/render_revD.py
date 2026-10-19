# -*- coding: utf-8 -*-
"""Rendus PNG de la rev D (matplotlib) : vue extérieure, coupe 3D avec HP, coupe de côté cotée."""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from airpath_check import load_stl

mod = load_stl(os.path.join(HERE, "ND91_revD_module.stl"))
frm = load_stl(os.path.join(HERE, "ND91_revD_frame.stl"))
drv = load_stl(os.path.join(HERE, "..", "..", "ND91-8_and_-4_3D_FIles", "ND91-8 and -4.stl")) + np.array([80.0, 146.0, 65.0])
OUT = os.path.join(HERE, "renders")
LIGHT = np.array([0.4, -0.5, 0.75]); LIGHT /= np.linalg.norm(LIGHT)

def shade(T, rgb):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    k = 0.35 + 0.65 * np.abs(n @ LIGHT)
    return np.clip(np.outer(k, rgb), 0, 1)

def add(ax, T, rgb, alpha=1.0):
    pc = Poly3DCollection(T, facecolors=shade(T, np.array(rgb)), edgecolor="none", alpha=alpha)
    ax.add_collection3d(pc)

def setup(ax, elev, azim):
    ax.set_xlim(0, 160); ax.set_ylim(40, 170); ax.set_zlim(0, 130)
    ax.set_box_aspect((160, 130, 130))
    ax.view_init(elev=elev, azim=azim)
    ax.set_xlabel("x"); ax.set_ylabel("y (→ arrière robot)"); ax.set_zlabel("z")

def clip(T, xmax):
    return T[T[:, :, 0].max(axis=1) <= xmax]

PLA, FRAME, DRV = (0.93, 0.93, 0.95), (0.55, 0.72, 0.95), (0.25, 0.25, 0.28)
# 1. exterior
fig = plt.figure(figsize=(9, 7)); ax = fig.add_subplot(111, projection="3d")
add(ax, mod, PLA); add(ax, frm, FRAME); add(ax, drv[::2], DRV)
setup(ax, 22, -125); ax.set_title("Rev D — module stade + cadre (bleu) + HP ND91-4")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "revD_exterieur.png"), dpi=110); plt.close(fig)
# 1b. view from the robot interior side (45 deg back)
fig = plt.figure(figsize=(9, 7)); ax = fig.add_subplot(111, projection="3d")
add(ax, mod, PLA); add(ax, frm, FRAME)
setup(ax, 25, -40); ax.set_title("Rev D — dos fermé à 45° (côté intérieur du robot)")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "revD_dos.png"), dpi=110); plt.close(fig)
# 2. cutaway (x <= 80)
fig = plt.figure(figsize=(9, 7)); ax = fig.add_subplot(111, projection="3d")
add(ax, clip(mod, 80.5), PLA); add(ax, clip(frm, 80.5), FRAME); add(ax, clip(drv, 80.5), DRV)
setup(ax, 16, 28); ax.set_title("Rev D — coupe à x = 80 (cavité, parois 3,2 mm, HP réel)")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "revD_coupe3d.png"), dpi=110); plt.close(fig)

# 3. 2D section at x = 80 (plane cut of the meshes) with Bernard plate/panel
def section(T, x0):
    segs = []
    d = T[:, :, 0] - x0
    for tri, dd in zip(T, d):
        s = np.sign(dd)
        if s.max() <= 0 or s.min() >= 0:
            continue
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if dd[i] * dd[j] < 0:
                t = dd[i] / (dd[i] - dd[j])
                pts.append(tri[i] + t * (tri[j] - tri[i]))
        if len(pts) == 2:
            segs.append(((pts[0][1], pts[0][2]), (pts[1][1], pts[1][2])))
    return segs
fig, ax = plt.subplots(figsize=(10, 7.5))
from matplotlib.collections import LineCollection
ax.add_collection(LineCollection(section(mod, 80.01), colors="k", linewidths=1.2))
ax.add_collection(LineCollection(section(frm, 80.01), colors="tab:blue", linewidths=1.2))
ax.add_collection(LineCollection(section(drv, 80.01), colors="0.45", linewidths=0.6))
ax.axvspan(157, 160, color="0.75", alpha=0.6); ax.text(158.5, 122, "part4b_back\n(y 157-160)", ha="center", fontsize=8)
ax.axvspan(160, 162.4, color="tab:orange", alpha=0.35); ax.text(161.2, 3, "panneau\narrière\n(plein !)", ha="center", fontsize=8)
ax.axhspan(18.1, 111.9, xmin=0, xmax=0, alpha=0)
ax.plot([157, 160], [18.1, 18.1], "w-", lw=3); ax.plot([157, 160], [111.9, 111.9], "w-", lw=3)
ax.annotate("cône à +Xmax : y 156,7", xy=(156.7, 65), xytext=(118, 125), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.annotate("dos à 45° (autoportant)", xy=(70, 90), xytext=(48, 122), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.annotate("bafflre 8 mm\n(face sur le plateau)", xy=(142, 20), xytext=(105, 2), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.annotate("cadre 10 mm", xy=(151, 15), xytext=(150, -8), arrowprops=dict(arrowstyle="->"), fontsize=9, color="tab:blue")
ax.annotate("passage de fils Ø1,8 (y 128)", xy=(128, 14.5), xytext=(70, 2), arrowprops=dict(arrowstyle="->"), fontsize=9)
ax.text(90, 60, "air 0,63 L net", fontsize=11, color="tab:green")
ax.set_xlim(40, 170); ax.set_ylim(-12, 132); ax.set_aspect("equal")
ax.set_xlabel("y (mm) — vers l'arrière du robot →"); ax.set_ylabel("z (mm)")
ax.set_title("Coupe x = 80 (axe du HP) — rev D dans Bernard")
ax.grid(alpha=0.25)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "revD_coupe2d.png"), dpi=110); plt.close(fig)
print("ok", os.listdir(OUT))
