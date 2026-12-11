"""Bounded real-valued scientific signal processing and synthesis."""
import cmath
import json
import math
import os
import subprocess
from omega_bridge import native_path
from omega_high_compute import _vector,_number,_check_finite

MAX_PLAN_FFT=1024


def _fft(values,inverse=False):
    n=len(values)
    if not n or n>16384 or n&(n-1): raise ValueError('FFT length must be a power of two')
    a=[complex(x) for x in values]; j=0
    for i in range(1,n):
        bit=n>>1
        while j&bit:
            j^=bit;bit>>=1
        j^=bit
        if i<j: a[i],a[j]=a[j],a[i]
    width=2
    while width<=n:
        for k in range(width//2):
            w=cmath.exp((2j if inverse else -2j)*math.pi*k/width)
            for i in range(k,n,width):
                u,v=a[i],w*a[i+width//2]
                a[i],a[i+width//2]=u+v,u-v
        width*=2
    if inverse: a=[v/n for v in a]
    _check_finite([part for z in a for part in (z.real,z.imag)])
    return a


def _rate(value):
    fs=_number(value)
    if fs<=0: raise ValueError('positive sample rate required')
    return fs


def _native_fft(x):
    path=native_path()
    if not path.is_file() or not os.access(path,os.X_OK): raise ValueError('native binary unavailable')
    try:
        proc=subprocess.run([str(path),'fft-stdin',str(len(x))],input=' '.join(map(repr,x)),capture_output=True,text=True,encoding='utf-8',check=True,timeout=10)
        r=json.loads(proc.stdout)
        if not isinstance(r,dict) or set(r)!={'real','imag'} or any(not isinstance(r[k],list) or len(r[k])!=len(x) for k in ('real','imag')): raise ValueError('native FFT shape')
        if any(type(v) not in (int,float) or not math.isfinite(v) for k in ('real','imag') for v in r[k]): raise ValueError('native FFT nonfinite')
        return [complex(a,b) for a,b in zip(r['real'],r['imag'])]
    except (OSError,subprocess.SubprocessError,ValueError,TypeError,ArithmeticError) as exc:
        raise ValueError('native FFT failed') from exc


def signal_spectrum(samples,sample_rate,backend='python'):
    """Single-sided amplitude spectrum; power-of-two samples, no padding."""
    x=_vector(samples,MAX_PLAN_FFT);fs=_rate(sample_rate);n=len(x)
    if n<2 or n&(n-1) or backend not in ('python','rust','auto'):
        raise ValueError('invalid FFT configuration')
    path=native_path()
    use_native=backend=='rust' or backend=='auto' and path.is_file() and os.access(path,os.X_OK)
    z=_native_fft(x) if use_native else _fft(x)
    if use_native:
        reference=_fft(x)
        scale=max(1.,math.fsum(map(abs,x)))
        if any(abs(a-b)>1e-10*scale for a,b in zip(z,reference)): raise ValueError('native FFT mismatch')
    amplitude=[abs(z[i])/n*(1 if i in (0,n//2) else 2) for i in range(n//2+1)]
    frequencies=[fs*(i/n) for i in range(n//2+1)]
    _check_finite(amplitude+frequencies)
    peak=max(range(len(amplitude)),key=amplitude.__getitem__)
    return dict(frequencies_hz=frequencies,amplitude=amplitude,peak_frequency_hz=frequencies[peak],
                peak_amplitude=amplitude[peak],sample_count=n,frequency_resolution_hz=fs/n,
                backend='rust' if use_native else 'python',verification='full_python_crosscheck' if use_native else 'radix2')


def signal_generate(frequencies,amplitudes,sample_rate,count=128,phases=None):
    """Create a deterministic sum of real sinusoidal components; phases in radians."""
    f=_vector(frequencies,16);a=_vector(amplitudes,16);fs=_rate(sample_rate)
    p=[0.]*len(f) if phases is None else _vector(phases,16)
    if len(f)!=len(a) or len(f)!=len(p) or any(not 0<=v<fs/2 for v in f) or type(count) is not int or not 1<=count<=1024:
        raise ValueError('invalid harmonic synthesis')
    samples=[math.fsum(amp*math.sin(2*math.pi*(hz/fs)*i+phase) for hz,amp,phase in zip(f,a,p)) for i in range(count)]
    _check_finite(samples)
    return dict(samples=samples,sample_rate_hz=fs,count=count,components=len(f),duration_s=count/fs)


def signal_convolve(samples,kernel):
    """Linear (not circular) convolution using zero-padded radix-2 FFT."""
    x=_vector(samples,1024);h=_vector(kernel,1024)
    size=len(x)+len(h)-1
    if size>1024: raise ValueError('convolution result budget')
    n=1<<(size-1).bit_length()
    a=_fft(x+[0.]*(n-len(x)));b=_fft(h+[0.]*(n-len(h)))
    z=_fft([u*v for u,v in zip(a,b)],True)
    scale=max(1.,math.fsum(map(abs,x))*math.fsum(map(abs,h)))
    if max(abs(v.imag) for v in z)>1e-10*scale: raise ValueError('unexpected imaginary residual')
    values=[v.real for v in z[:size]]
    _check_finite(values)
    return dict(values=values,count=size,fft_length=n,method='fft_linear_convolution')


def fir_lowpass(cutoff_hz,sample_rate,taps=31):
    """Design a symmetric Hamming-window low-pass FIR with unit DC gain."""
    fs=_rate(sample_rate);fc=_number(cutoff_hz)
    if not 0<fc<fs/2 or type(taps) is not int or not 3<=taps<=127 or taps%2==0:
        raise ValueError('invalid FIR design parameters')
    ratio=fc/fs;mid=(taps-1)//2
    h=[]
    for i in range(taps):
        k=i-mid
        ideal=2*ratio if k==0 else math.sin(2*math.pi*ratio*k)/(math.pi*k)
        h.append(ideal*(.54-.46*math.cos(2*math.pi*i/(taps-1))))
    gain=math.fsum(h)
    if abs(gain)<1e-15: raise ValueError('degenerate FIR design')
    h=[v/gain for v in h];_check_finite(h)
    return dict(coefficients=h,dc_gain=math.fsum(h),cutoff_hz=fc,sample_rate_hz=fs,
                group_delay_samples=mid,taps=taps,method='hamming_windowed_sinc')
