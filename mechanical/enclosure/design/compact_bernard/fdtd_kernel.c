/* fdtd_kernel.c — noyau C (OpenMP) de fdtd_core.py ; compilé automatiquement :
   gcc -O3 -fopenmp -shared -fPIC fdtd_kernel.c -o fdtd_kernel.so
   Tableaux C-contigus float32 / uint8, mêmes formes que fdtd_core.Sim. */
#include <stdint.h>
#include <stddef.h>
#define IDX(i,j,k,ny,nz) (((size_t)(i)*(ny)+(j))*(nz)+(k))

void upd_v(int nx, int ny, int nz, const float *p, float *vx, float *vy, float *vz,
           const uint8_t *ox, const uint8_t *oy, const uint8_t *oz, float kv)
{
    #pragma omp parallel for schedule(static)
    for (int i = 0; i < nx; i++) {
        for (int j = 0; j < ny; j++) {
            for (int k = 0; k < nz; k++) {
                float pc = p[IDX(i,j,k,ny,nz)];
                if (i > 0 && ox[IDX(i-1,j,k,ny,nz)])
                    vx[IDX(i,j,k,ny,nz)] -= kv * (pc - p[IDX(i-1,j,k,ny,nz)]);
                if (j > 0 && oy[IDX(i,j-1,k,ny-1,nz)])
                    vy[IDX(i,j,k,ny+1,nz)] -= kv * (pc - p[IDX(i,j-1,k,ny,nz)]);
                if (k > 0 && oz[IDX(i,j,k-1,ny,nz-1)])
                    vz[IDX(i,j,k,ny,nz+1)] -= kv * (pc - p[IDX(i,j,k-1,ny,nz)]);
            }
        }
    }
}

void upd_p(int nx, int ny, int nz, float *p, const float *vx, const float *vy, const float *vz,
           const uint8_t *air, float kp)
{
    #pragma omp parallel for schedule(static)
    for (int i = 0; i < nx; i++) {
        for (int j = 0; j < ny; j++) {
            for (int k = 0; k < nz; k++) {
                size_t c = IDX(i,j,k,ny,nz);
                if (!air[c]) continue;
                float d = (vx[IDX(i+1,j,k,ny,nz)] - vx[c])
                        + (vy[IDX(i,j+1,k,ny+1,nz)] - vy[IDX(i,j,k,ny+1,nz)])
                        + (vz[IDX(i,j,k+1,ny,nz+1)] - vz[IDX(i,j,k,ny,nz+1)]);
                p[c] -= kp * d;
            }
        }
    }
}
