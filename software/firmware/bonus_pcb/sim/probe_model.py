#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
# Cycle-level model of the LRCLK calibration (USART1 MSPIM + Timer1 + probe),
# mirrors srcs/i2s/i2s_probe.c. simavr cannot emulate MSPIM, this covers it.
# Cycle-level model of USART1 MSPIM + Timer1 LRCLK + probe capture, mirroring i2s_probe.c
import random
N=32; SC=3; FIRST=3; ROUNDS=10; AVG=8; TOL=2

def run(ubrr, k_true, tdelta, phi0, seed):
    rnd=random.Random(seed)
    B=2*(ubrr+1); H=16*B
    tu0=0                                   # stream byte 0 (L_hi) starts at t=0
    st={'phi':phi0}                         # LRCLK rising edges at phi + 2H m
    ring=[0x80,0,0,0]*64
    def sclk(t): j=(t-tu0)%B; return 1 if j>=B//2 else 0
    def sdin(t):
        j=(t-tu0)//B; n=j//8; bit=7-(j%8); return (ring[n%256]>>bit)&1
    def lrclk(t): return 1 if (t-st['phi'])%(2*H)<H else 0
    def tcnt(t): return (t-st['phi']-tdelta)%H   # toggle happens ~tdelta after wrap
    lap=[0]
    def capture():
        lap[0]+=1
        E=tu0+(256*lap[0]+255)*8*B          # byte 255 of this lap starts
        tc=E+39+rnd.randint(5,10)           # ISR return + poll latency
        t=tcnt(tc)
        smp=[]
        for i in range(N):
            ts=tc+FIRST+SC*i-1              # synchronizer: value from 1 cycle earlier
            smp.append((sclk(ts)<<4)|(lrclk(ts)<<5)|(sdin(ts)<<3))
        return t,smp
    lvl=lambda s,i,b:(s[i]>>b)&1
    def wrap(v):
        while v>=H: v-=2*H
        while v<-H: v+=2*H
        return v
    def measure():
        t,s=capture()
        rise=next((i for i in range(1,N) if not lvl(s,i-1,3) and lvl(s,i,3)),-1)
        if rise<0: return None
        edge=next((i for i in range(1,N) if lvl(s,i-1,5)!=lvl(s,i,5)),-1)
        if edge>0:
            tt=edge*SC; r=tt if lvl(s,edge,5) else tt+H
        else:
            nt=H-t-FIRST
            if nt<=0: nt+=H
            r=nt+H if lvl(s,0,5) else nt
        return wrap(r-rise*SC)
    def avg():
        tot=0
        for i in range(AVG):
            e=measure()
            if abs(e)>3*SC: return e
            tot+=e
        return int((tot+(-AVG//2 if tot<0 else AVG//2))/AVG) if tot>=0 else -int((-tot+AVG//2)//AVG)
    def shift(c,lat):
        flip=0
        while c>=H//2: c-=H; flip^=1
        while c<-H//2: c+=H; flip^=1
        if flip: st['phi']+=H
        delta=c+lat
        st['phi']-= (delta-k_true)
    lat=9; adj=False; e=0
    for r in range(ROUNDS):
        e=avg()
        if abs(e)<=TOL: break
        if adj and abs(e)<16: lat+=e
        shift(e,lat); adj=True
    true_err=wrap(st['phi']-tu0)
    return e,true_err,r

worst=0; fails=0; total=0
for ubrr in (5,6):
    B=2*(ubrr+1); H=16*B
    for k in (7,8,9,10,11,12):
        for td in (0,1,2):
            for phi in range(0,2*H,1):
                e,te,r=run(ubrr,k,td,phi,phi*31+k)
                total+=1
                if abs(te)>B//2-1: fails+=1
                worst=max(worst,abs(te))
print('cases',total,'fails(|err| >= half bit -1)',fails,'worst true error (cycles)',worst)
