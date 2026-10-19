# -*- coding: utf-8 -*-
"""
fdtd_core — FDTD acoustique 3D (grille décalée p / v, numpy seul), v2.

Remplace fdtd2d/fdtd3d/fdtd_scan (archivés dans fdtd_v1_deprecated/, NON VALIDÉS).

Conventions
  * p aux centres des cellules, vx/vy/vz aux faces ; cellule air / solide (masque booléen).
  * Face entre deux cellules d'air : mise à jour par le gradient de p. Face touchant un
    solide : v = 0 (paroi rigide).
  * Bord « ouvert » : couche de cellules `release` où p est forcé à 0 (pression nulle).
    Pour une petite source rayonnante (ka << 1) placée à une distance R >> a de cette
    couche, la masse de rayonnement est correcte à O(a/R) près ; il n'y a pas de résistance
    de rayonnement réaliste, ce qui est sans effet sur l'identification des accords.
  * HP : membrane = ensemble de faces y à un plan j_m (côté arrière = cellules j_m-1,
    côté avant = cellules j_m). Vitesse imposée vd·Sd/A_faces (débit = Sd·vd exactement) ;
    force Sd·(p_arrière - p_avant) ; ODE électro-mécanique intégrée à chaque pas.
    La masse Mms (DATS, mesurée à l'air libre) inclut la masse d'air rayonnée des deux faces ;
    le FDTD la recrée, donc on retire 2·(8/3)·rho·a^3 (≈ 0,19 g).
  * Sortie : impédance électrique Z(f) = V(f)/I(f) (FFT, impulsion de tension large bande) —
    l'observable du test d'acceptation, comparable à sim1d.
"""
import ctypes, math, os, subprocess
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = None
def _kernel():
    """C/OpenMP kernel (fdtd_kernel.c), compiled on first use; None -> numpy fallback."""
    global _LIB
    if _LIB is not None:
        return _LIB or None
    so = os.path.join(_HERE, "fdtd_kernel.so")
    src = os.path.join(_HERE, "fdtd_kernel.c")
    try:
        if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
            subprocess.check_call(["gcc", "-O3", "-march=native", "-fopenmp", "-shared", "-fPIC", src, "-o", so])
        lib = ctypes.CDLL(so)
        f32 = np.ctypeslib.ndpointer(np.float32, flags="C_CONTIGUOUS")
        u8 = np.ctypeslib.ndpointer(np.uint8, flags="C_CONTIGUOUS")
        I = ctypes.c_int
        lib.upd_v.argtypes = [I, I, I, f32, f32, f32, f32, u8, u8, u8, ctypes.c_float]
        lib.upd_p.argtypes = [I, I, I, f32, f32, f32, f32, u8, ctypes.c_float]
        _LIB = lib
    except Exception as e:      # no compiler: numpy path
        print("fdtd_core: C kernel unavailable (%s), numpy fallback" % e)
        _LIB = False
    return _LIB or None

C0, RHO = 343.0, 1.204

class Driver:
    def __init__(self, Re=4.28, Le=0.832e-3, Bl=4.59, Mms=4.8e-3, Cms=0.96e-3, Qms=4.24, Fs=74.0, Sd=30.4e-4):
        self.Re, self.Le, self.Bl, self.Cms, self.Sd = Re, Le, Bl, Cms, Sd
        self.Rms = 2 * math.pi * Fs * Mms / Qms
        a = math.sqrt(Sd / math.pi)
        self.Mms = Mms
        self.Mmd = Mms - 2.0 * (8.0 / 3.0) * RHO * a ** 3

class Sim:
    def __init__(self, air, dx, release=None, cfl=0.95, sigma=0.0):
        self.air = np.ascontiguousarray(air.astype(bool))
        self.dx = dx
        self.dt = cfl * dx / (C0 * math.sqrt(3.0))
        nx, ny, nz = air.shape
        self.shape = (nx, ny, nz)
        f = np.float32
        self.p = np.zeros(air.shape, f)
        self.vx = np.zeros((nx + 1, ny, nz), f)
        self.vy = np.zeros((nx, ny + 1, nz), f)
        self.vz = np.zeros((nx, ny, nz + 1), f)
        a = self.air
        self.ox = np.ascontiguousarray((a[:-1] & a[1:]).astype(np.uint8))
        self.oy = np.ascontiguousarray((a[:, :-1] & a[:, 1:]).astype(np.uint8))
        self.oz = np.ascontiguousarray((a[:, :, :-1] & a[:, :, 1:]).astype(np.uint8))
        self.air_u8 = a.astype(np.uint8)
        self.release_idx = None if release is None else np.flatnonzero(release)
        self.kv = self.dt / (RHO * dx)
        self.kp = RHO * C0 * C0 * self.dt / dx
        self.drv = None
        self.t = 0.0
        self.lib = _kernel()
        # optional uniform air loss: dp/dt = -sigma p (lumped equivalent: conductance sigma*C)
        self.damp = np.float32(math.exp(-sigma * self.dt)) if sigma > 0 else None
        self.ap = None          # optional per-cell pressure attenuation (absorbing sponge)
        self.av = None          # optional per-face velocity attenuation (vx, vy, vz): porous flow resistance
        self.vsrc = None        # optional prescribed-velocity piston (see add_velocity_source)

    def add_velocity_source(self, axis, face_index, mask2d, sign=+1.0):
        """Prescribed-velocity piston (no driver ODE): faces normal to `axis` at index `face_index`
        (velocity-array index), selected by mask2d over the two other axes. step(Vg) then sets
        these faces to sign*Vg (m/s). Behind the piston must be solid (its faces are not
        pressure-updated anyway)."""
        arrs = (self.vx, self.vy, self.vz)
        shp = arrs[axis].shape
        ii, kk = np.nonzero(mask2d)
        fi = np.full_like(ii, face_index)
        if axis == 0:
            idx = np.ravel_multi_index((fi, ii, kk), shp)
        elif axis == 1:
            idx = np.ravel_multi_index((ii, fi, kk), shp)
        else:
            idx = np.ravel_multi_index((ii, kk, fi), shp)
        self.vsrc = (axis, idx, float(sign))
        self.A_faces = len(ii) * self.dx ** 2

    def set_porous(self, cells, R):
        """Darcy flow resistance R (Pa.s/m2) in `cells` (bool): rho dv/dt = -grad p - R v on faces
        touching a porous cell. (Equivalent fluid without porosity/tortuosity corrections.)"""
        k = np.float32(math.exp(-R / RHO * self.dt))
        c = cells
        ax = np.ones(self.vx.shape, np.float32); ay = np.ones(self.vy.shape, np.float32); az = np.ones(self.vz.shape, np.float32)
        ax[1:-1][c[:-1] | c[1:]] = k
        ay[:, 1:-1][c[:, :-1] | c[:, 1:]] = k
        az[:, :, 1:-1][c[:, :, :-1] | c[:, :, 1:]] = k
        self.av = (ax, ay, az)

    def set_sponge(self, n_layers, strength=0.08):
        """Graded pressure+velocity damping on the n outer cell layers of the domain."""
        nx, ny, nz = self.shape
        d = np.full(self.shape, 1e9, np.float32)
        for ax_, n_ in enumerate((nx, ny, nz)):
            idx = np.arange(n_, dtype=np.float32)
            dd = np.minimum(idx, n_ - 1 - idx)
            sh = [1, 1, 1]; sh[ax_] = n_
            d = np.minimum(d, dd.reshape(sh))
        w = np.clip((n_layers - d) / n_layers, 0, 1)
        self.ap = (1.0 - strength * w ** 2).astype(np.float32)

    def add_driver(self, drv, j_m, disk_xz, seal_xz=None):
        """disk_xz: bool (nx, nz) mask of membrane faces at the y-face index j_m.
        seal_xz: faces of the same plane to close (rigid baffle / surround / frame ring);
        without it, air cells on both sides of the plane stay connected around the disk."""
        assert self.air[:, j_m - 1, :][disk_xz].all(), "membrane rear cells must be air"
        # front side may be solid (rear-only coupling: front pressure taken as 0)
        self.front_air = bool(self.air[:, j_m, :][disk_xz].all())
        self.drv = drv
        self.j_m = j_m
        self.disk = disk_xz
        A = disk_xz.sum() * self.dx ** 2
        self.vscale = drv.Sd / A
        nx, ny, nz = self.shape
        ii, kk = np.nonzero(disk_xz)
        self.oy[ii, j_m - 1, kk] = 0          # membrane faces are driven, not pressure-updated
        if seal_xz is not None:
            si, sk = np.nonzero(seal_xz & ~disk_xz)
            self.oy[si, j_m - 1, sk] = 0
        self.idx_face = np.ravel_multi_index((ii, np.full_like(ii, j_m), kk), (nx, ny + 1, nz))
        self.idx_rear = np.ravel_multi_index((ii, np.full_like(ii, j_m - 1), kk), (nx, ny, nz))
        self.idx_front = np.ravel_multi_index((ii, np.full_like(ii, j_m), kk), (nx, ny, nz))
        self.vd = self.I = self.x = 0.0
        self.A_faces = A

    def step(self, Vg=0.0):
        p, vx, vy, vz = self.p, self.vx, self.vy, self.vz
        nx, ny, nz = self.shape
        if self.lib:
            self.lib.upd_v(nx, ny, nz, p, vx, vy, vz, self.ox, self.oy, self.oz, self.kv)
        else:
            vx[1:-1] -= self.kv * (p[1:] - p[:-1]) * self.ox
            vy[:, 1:-1] -= self.kv * (p[:, 1:] - p[:, :-1]) * self.oy
            vz[:, :, 1:-1] -= self.kv * (p[:, :, 1:] - p[:, :, :-1]) * self.oz
        if self.av is not None:
            vx *= self.av[0]; vy *= self.av[1]; vz *= self.av[2]
        if self.vsrc is not None:
            ax_, idx_, sg_ = self.vsrc
            (vx, vy, vz)[ax_].reshape(-1)[idx_] = sg_ * Vg
        if self.drv is not None:
            d = self.drv
            pf_ = p.reshape(-1)
            pr = float(pf_[self.idx_rear].mean())
            pf = float(pf_[self.idx_front].mean()) if self.front_air else 0.0
            F = d.Bl * self.I - d.Rms * self.vd - self.x / d.Cms + d.Sd * (pr - pf)
            self.vd += self.dt * F / d.Mmd
            self.I += self.dt * (Vg - d.Re * self.I - d.Bl * self.vd) / d.Le
            self.x += self.dt * self.vd
            vy.reshape(-1)[self.idx_face] = self.vd * self.vscale
        if self.lib:
            self.lib.upd_p(nx, ny, nz, p, vx, vy, vz, self.air_u8, self.kp)
        else:
            div = (vx[1:] - vx[:-1]) + (vy[:, 1:] - vy[:, :-1]) + (vz[:, :, 1:] - vz[:, :, :-1])
            p -= self.kp * div * self.air_u8
        if self.damp is not None:
            p *= self.damp
        if self.ap is not None:
            p *= self.ap
        if self.release_idx is not None:
            p.reshape(-1)[self.release_idx] = 0.0
        self.t += self.dt

def pulse_voltage(t, fmax=1500.0, t0=None, amp=2.83):
    """Gaussian-derivative-free broadband pulse (Gaussian), spectrum flat-ish below ~fmax/2."""
    s = 1.0 / (2 * math.pi * fmax / 3.0)
    t0 = t0 if t0 is not None else 5 * s
    return amp * math.exp(-0.5 * ((t - t0) / s) ** 2)

def impedance_from_run(V, I, dt, fmin, fmax, pad=8):
    n = len(V)
    N = 1 << int(math.ceil(math.log2(n * pad)))
    Vf = np.fft.rfft(V, N); If = np.fft.rfft(I, N)
    f = np.fft.rfftfreq(N, dt)
    m = (f >= fmin) & (f <= fmax)
    return f[m], np.abs(Vf[m] / If[m])

def ring_freq(sig, dt, fmin, fmax, pad=16):
    s = np.asarray(sig) - np.mean(sig)
    N = 1 << int(math.ceil(math.log2(len(s) * pad)))
    S = np.abs(np.fft.rfft(s * np.hanning(len(s)), N))
    f = np.fft.rfftfreq(N, dt)
    m = (f >= fmin) & (f <= fmax)
    return float(f[m][np.argmax(S[m])])

def lumped_sealed_Z(f, drv, Vb):
    w = 2 * np.pi * f
    Cab = Vb / (RHO * C0 * C0)
    Zm = drv.Rms + 1j * w * drv.Mms + 1.0 / (1j * w * drv.Cms) + drv.Sd ** 2 / (1j * w * Cab)
    return np.abs(drv.Re + 1j * w * drv.Le + drv.Bl ** 2 / Zm)
