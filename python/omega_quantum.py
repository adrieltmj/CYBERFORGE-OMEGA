"""Bounded one-dimensional quantum mechanics in dimensionless units (hbar=1)."""
import math
import cmath
from omega_simulation import _number, _integer
from omega_spectral import symmetric_eigen

MAX_NODES = 16
MAX_STEPS = 512
MAX_SAMPLES = 64


def _hamiltonian(potential, spacing, mass):
    if not isinstance(potential,list) or not 2<=len(potential)<=MAX_NODES:
        raise ValueError('invalid quantum grid size')
    v = [_number(x,-1000,1000) for x in potential]
    dx = _number(spacing,.05,10)
    m = _number(mass,.1,100)
    n = len(v)
    a = 1/(2*m*dx*dx)
    h = [[(2*a+v[i]) if i==j else -a if abs(i-j)==1 else 0.0
          for j in range(n)] for i in range(n)]
    return h,dx,m


def _spectrum(h):
    result = symmetric_eigen(h)
    if result['scaled_residual_max']>1e-10 or result['orthogonality_error_max']>1e-10:
        raise ValueError('quantum eigensystem residual exceeds tolerance')
    return result


def stationary_schrodinger_1d(potential, spacing=1.0, mass=1.0, states=2):
    """Second-order finite differences, zero Dirichlet endpoints.

    Dimensionless units with hbar=1; potential contains interior node values.
    Eigenvectors have discrete Euclidean norm one. Probability masses are
    squares of these coefficients, not continuum probability densities.
    """
    h,dx,m = _hamiltonian(potential,spacing,mass)
    n = len(h)
    count = _integer(states,1,n)
    result = _spectrum(h)
    wavefunctions = [[row[j] for row in result['eigenvectors']] for j in range(count)]
    probabilities = [[a*a for a in psi] for psi in wavefunctions]
    return {'method':'finite_difference_symmetric_eigensystem',
            'units':'dimensionless_hbar_one','boundary':'zero_dirichlet',
            'interior_nodes':n,'spacing':dx,'mass':m,'domain_length':(n+1)*dx,
            'positions':[(i+1)*dx for i in range(n)],
            'energies':result['eigenvalues'][:count],
            'wavefunctions':wavefunctions,'probability_masses':probabilities,
            'max_normalization_error':max(abs(math.fsum(p)-1) for p in probabilities),
            'scaled_residual_max':result['scaled_residual_max'],
            'orthogonality_error_max':result['orthogonality_error_max'],
            'continuous_accuracy_certified':False}


def _complex_sum(values):
    values = list(values)
    return complex(math.fsum(z.real for z in values),math.fsum(z.imag for z in values))


def quantum_evolution_1d(potential, initial_real, initial_imag=None,
                         spacing=1.0, mass=1.0, dt=.1, steps=100, sample_every=10):
    """Evolve the discrete time-independent Hamiltonian by spectral phases.

    Initial state is explicitly normalized once. No subsequent normalization
    masks numerical error. Samples include initial and final probability masses.
    Energy and norm diagnostics refer to the discrete model, not the continuum.
    """
    h,dx,m = _hamiltonian(potential,spacing,mass)
    n = len(h)
    if not isinstance(initial_real,list) or len(initial_real)!=n:
        raise ValueError('invalid real wavefunction')
    if initial_imag is None:
        initial_imag = [0.0]*n
    if not isinstance(initial_imag,list) or len(initial_imag)!=n:
        raise ValueError('invalid imaginary wavefunction')
    real = [_number(x,-1e6,1e6) for x in initial_real]
    imag = [_number(x,-1e6,1e6) for x in initial_imag]
    norm = math.hypot(*(real+imag))
    if norm<1e-12:
        raise ValueError('initial wavefunction norm too small')
    psi = [complex(a/norm,b/norm) for a,b in zip(real,imag)]
    dt = _number(dt,1e-6,10)
    steps = _integer(steps,1,MAX_STEPS)
    stride = _integer(sample_every,1,MAX_STEPS)
    if (steps+stride-1)//stride+1>MAX_SAMPLES:
        raise ValueError('quantum sample budget exceeded')
    result = _spectrum(h)
    energies,vectors = result['eigenvalues'],result['eigenvectors']
    if max(map(abs,energies))*steps*dt>1e6:
        raise ValueError('quantum phase budget exceeded')
    coeff = [_complex_sum(vectors[i][j]*psi[i] for i in range(n)) for j in range(n)]
    def energy(state):
        return math.fsum((state[i].conjugate()*_complex_sum(h[i][j]*state[j]
                           for j in range(n))).real for i in range(n))
    initial_energy = energy(psi)
    def sample(i,state):
        p = [abs(z)**2 for z in state]
        return {'time':i*dt,'probability_masses':p,'norm_squared':math.fsum(p),
                'energy':energy(state)}
    history = [sample(0,psi)]
    max_norm_error = abs(history[0]['norm_squared']-1)
    max_energy_drift = 0.0
    state = psi
    for i in range(stride,steps+stride,stride):
        j = min(i,steps)
        phases = [c*cmath.exp(-1j*e*j*dt) for c,e in zip(coeff,energies)]
        state = [_complex_sum(vectors[k][l]*phases[l] for l in range(n)) for k in range(n)]
        s = sample(j,state)
        history.append(s)
        max_norm_error = max(max_norm_error,abs(s['norm_squared']-1))
        max_energy_drift = max(max_energy_drift,abs(s['energy']-initial_energy))
        if j==steps:
            break
    energy_scale = max(1.0,max(map(abs,energies)))
    if max_norm_error>1e-9 or max_energy_drift>1e-9*energy_scale:
        raise ValueError('quantum conservation diagnostic exceeded tolerance')
    return {'method':'discrete_spectral_propagation','units':'dimensionless_hbar_one',
            'boundary':'zero_dirichlet','interior_nodes':n,'spacing':dx,'mass':m,
            'domain_length':(n+1)*dx,'time':steps*dt,'dt':dt,'steps':steps,
            'initial_input_norm':norm,'initial_energy':initial_energy,
            'final_energy':history[-1]['energy'],'final_real':[z.real for z in state],
            'final_imag':[z.imag for z in state],
            'probability_masses':history[-1]['probability_masses'],'trajectory':history,
            'max_sampled_norm_error':max_norm_error,
            'max_sampled_energy_drift':max_energy_drift,
            'scaled_residual_max':result['scaled_residual_max'],
            'orthogonality_error_max':result['orthogonality_error_max'],
            'continuous_accuracy_certified':False}
