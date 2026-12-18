"""Offline, deterministic Red Pitaya loopback model. No device access.
Usage: python rp_phase2.py [--ceiling 2.25] [--out results]
Requires numpy, scipy, matplotlib. All targets, delays and phase ramps are synthetic.
"""
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.signal import hilbert, find_peaks
from scipy.signal.windows import hann
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
C = 299792458.
D = 256
FS = 125e6 / D
M, N = 32, 512
F0, B = 5e6, 40e6   # virtual Hz
T = N / FS
DR, DF = C/(2*B), 1/(M*T)
P = 16  # zero-padding is used for plotting and interpolation only
R = np.fft.fftshift(np.fft.fftfreq(N*P))*N*DR
F = np.fft.fftshift(np.fft.fftfreq(M*4, T))
def chirp(r=0.):
    # Periodic, time-dilated chirp. The fractional lag is evaluated before sampling.
    t = (np.arange(N)/FS - D*2*r/C) % T
    return np.exp(2j*np.pi*(F0/D*t + 0.5*(B/D)/T*t*t))
def waves(ceiling):
    ix = np.arange(M)[:,None]
    def target(r, k, a):
        return a*np.real(chirp(r)[None,:]*np.exp(2j*np.pi*k*ix/M))
    ref = target(0,0,1.)
    leak = target(0,0,.65)
    static = target(ceiling,0,.13)
    echo = leak+static+target(5*DR,2,.22)+target(8*DR,-3,.18)
    assert max(abs(ref).max(),abs(echo).max()) < 1.3
    return tuple(x/1.3 for x in (ref,echo,leak,static))
def measure(x,rng):
    return np.round((x + .0015*rng.normal(size=x.shape))*8191)/8191
def process(ref,echo):
    # Real loopback inputs. conj(reference) * echo gives negative range frequency.
    z = hilbert(ref,axis=1).conj()*hilbert(echo,axis=1)
    z *= hann(N,sym=False)[None,:]*hann(M,sym=False)[:,None]
    z = np.fft.ifft(z,n=N*P,axis=1)*(N*P)
    return np.fft.fftshift(np.fft.fft(z,n=M*4,axis=0))
def estimate(a):
    i,j=np.unravel_index(np.argmax(np.abs(a)),a.shape)
    return float(R[j]),float(F[i])
def validate(ref,echo,leak,static,ceiling,raw,corrected):
    tests=[]
    for signal,r,k in [(leak,0,0),(static,ceiling,0),(echo-leak-static,5*DR,2)]:
        x,y=estimate(process(ref,signal))
        assert abs(x-r)<DR/2 and abs(y-k*DF)<DF/2
    for data,r,k in [(raw,0,0),(corrected,ceiling,0),(raw,5*DR,2),(raw,8*DR,-3)]:
        # Compare the strongest peak over the full range at each tested phase rate.
        row=np.argmin(abs(F-k*DF))
        j=np.argmax(abs(data[row]))
        i=np.argmax(abs(data[:,j]))
        assert abs(R[j]-r)<DR/2 and abs(F[i]-k*DF)<DF/2
        tests.append(dict(map='raw' if data is raw else 'calibrated',nominal_m=r,
                          observed_m=float(R[j]),injected_Hz=k*DF,peak_Hz=float(F[i])))
    return tests
def draw(raw,corrected,ceiling,path):
    norm = np.max(abs(raw))
    def db(x): return 20*np.log10(np.maximum(abs(x)/norm,1e-8))
    fig = plt.figure(figsize=(10,8.6),facecolor='#f5f8fb')
    ink='#102a43'
    fig.text(.085,.946,'Range–Doppler map',fontsize=23,weight='bold',color=ink)
    fig.text(.915,.95,'SIMULATION   /   NO RF CAPTURE',ha='right',fontsize=10,color='#086a73',weight='bold')
    fig.text(.085,.907,'32 chirps   ×   512 samples      |      488.281 kSa/s      |      40 MHz virtual sweep      |      256× time stretch',fontsize=10.3,color='#435871')
    ax=fig.add_axes([.10,.495,.755,.36])
    mask=(R>=-5)&(R<=40)
    sel=(F>=-210)&(F<=210)
    rr,ff=R[mask],F[sel]
    dx,dy=DR/(2*P),DF/8
    im=ax.imshow(db(raw[sel][:,mask]),extent=[rr[0]-dx,rr[-1]+dx,ff[0]-dy,ff[-1]+dy],
        origin='lower',aspect='auto',cmap='inferno',vmin=-55,vmax=0,interpolation='nearest')
    bar=fig.colorbar(im,cax=fig.add_axes([.875,.495,.018,.36]))
    bar.set_label('dB relative to raw peak',color=ink)
    bar.outline.set_visible(False)
    ax.set_ylabel('Injected Doppler (Hz)')
    ax.set_xlabel('Virtual range (m)')
    ax.set_xlim(-4,39)
    ax.set_ylim(-200,200)
    ax.set_yticks(np.arange(-200,201,50))
    ax.xaxis.set_major_locator(MultipleLocator(5))
    for x,y,tx,ty,s in [(0,0,-2.6,125,'Leakage + ceiling\none static peak'),(5*DR,2*DF,13,150,f'{5*DR:.2f} m   /   +{2*DF:.1f} Hz'),(8*DR,-3*DF,16,-169,f'{8*DR:.2f} m   /   −{3*DF:.1f} Hz')]:
        ax.annotate(s,xy=(x,y),xytext=(tx,ty),color='white',fontsize=10.5,weight='medium',
             arrowprops=dict(arrowstyle='-',color='white',lw=1,shrinkB=5),va='center')
    fig.text(.1,.385,'Static returns at 0 Hz',weight='bold',fontsize=15,color=ink)
    fig.text(.1,.351,'A separate leakage-only reference reveals the simulated reflector. Both traces use the same dB scale.',fontsize=10.2,color='#435871')
    ax=fig.add_axes([.10,.125,.8,.192])
    ax.axvspan(2,2.5,color='#badbee',alpha=.7)
    ax.axvline(ceiling,color='#1b759c',ls=':',lw=1.3)
    ax.axvline(0,color='#829ab1',lw=1,ls='--')
    for data,col,lab in [(raw,'#a14710','Raw loopback'),(corrected,'#00787e','After reference subtraction')]:
        ax.plot(R,db(data[len(F)//2]),lw=2.6,c=col,label=lab)
    ax.set_ylim(-45,4)
    ax.set_xlim(-2,12)
    ax.set_ylabel('Relative level (dB)')
    ax.set_xlabel('Virtual range (m)')
    ax.set_yticks([-40,-30,-20,-10,0])
    ax.grid(axis='y',color='#dae3ec',lw=.7)
    ax.legend(frameon=False,loc='upper right',fontsize=10)
    ax.text(ceiling+.23,-40,f'{ceiling:.2f} m input',color='#176188',size=10)
    for spine in ax.spines.values(): spine.set_visible(False)
    fig.text(.1,.029,f'Nominal range resolution {DR:.2f} m    •    Doppler bin {DF:.2f} Hz    •    Phase ramps are synthetic. No ceiling was measured.',fontsize=10,color='#435871')
    fig.savefig(path,dpi=180)
    plt.close(fig)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=Path('results'))
    p.add_argument('--ceiling',type=float,default=2.25)
    args=p.parse_args()
    if not 2<=args.ceiling<=2.5: p.error('Choose a ceiling distance between 2 and 2.5 m')
    args.out.mkdir(exist_ok=True,parents=True)
    ref,echo,leak,static=waves(args.ceiling)
    rng=np.random.default_rng(20261218)
    ch1,ch2,bg=(measure(x,rng) for x in [ref,echo,leak])
    raw=process(ch1,ch2)
    corrected=process(ch1,ch2-bg)  # ideal timing/gain match in the simulation
    tests=validate(ref,echo,leak,static,args.ceiling,raw,corrected)
    assert ref.size==echo.size==16384 and max(np.max(abs(x)) for x in [ch1,ch2,bg])<1
    peaks=find_peaks(abs(raw[len(F)//2]))[0]
    count=int(np.sum((R[peaks]>=-2)&(R[peaks]<=6)))
    assert count==1
    info=dict(mode='SIMULATION ONLY',virtual_range_resolution_m=DR,doppler_bin_Hz=DF,
              ceiling_m=args.ceiling,zero_doppler_peaks_near_origin=count,
              physical_band_Hz=[F0/D,(F0+B)/D],frame_s=T*M,sample_rate=FS,
              stretch=D,seed=20261218,checks=tests)
    np.savez_compressed(args.out/'synthetic_frame.npz',out1=ref,out2=echo,leak_only=leak,
                        in1=ch1,in2=ch2,background=bg)
    (args.out/'summary.json').write_text(json.dumps(info,indent=2))
    draw(raw,corrected,args.ceiling,args.out/'Range-Doppler.png')
    print(json.dumps(info,indent=2))
if __name__=='__main__':
    main()
