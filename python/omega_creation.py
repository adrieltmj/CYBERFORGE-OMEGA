"""DAEDALUS: structured scientific design, without arbitrary code or implicit execution."""
import hashlib
import json
import math
from omega_atlas import analyze_plan
from omega_optimization import prepare_box,prepare_allocation
from omega_model_search import prepare_search
from omega_high_compute import _matrix,_vector,_number
from omega_precision import _rational
from omega_resources import MAX_CREDITS, enforce_budget, estimate_validated
from omega_workbench import canonical,validate_plan

# Each skill declares its contract and a reproducible example.
SKILLS={
    'constrained_fit': dict(title='Optimiser un modèle sous contraintes',required=['matrix','rhs','lower','upper'],optional=['ridge','iterations','tolerance'],example=dict(matrix=[[1,0],[0,1]],rhs=[4,2],lower=[0,0],upper=[3,3],ridge=0)),
    'resource_design': dict(title='Optimiser une allocation de ressources',required=['weights','values','capacity'],optional=[],example=dict(weights=[2,3,4,5],values=[3,5,6,8],capacity=7)),
    'classifier_design': dict(title='Construire et sélectionner un classificateur',required=['candidates','train_rows','train_labels','validation_rows','validation_labels','test_rows','test_labels'],optional=['epochs','patience','seed','batch_size'],
        example=dict(candidates=[{'widths':[1,3,2],'rate':.03},{'widths':[1,4,2],'rate':.05}],train_rows=[[-3],[-2],[2],[3]],train_labels=[0,0,1,1],validation_rows=[[-1],[1]],validation_labels=[0,1],test_rows=[[-1.5],[1.5]],test_labels=[0,1],epochs=30,patience=8)),
    'linear_model': dict(title='Construire un modèle linéaire',required=['matrix','rhs'],optional=['arithmetic'],
        example=dict(matrix=[[1,0],[1,1],[1,2]],rhs=[1,3,5],arithmetic='float')),
    'interpolate': dict(title='Créer un polynôme exact',required=['points'],optional=[],
        example=dict(points=[[0,1],[1,3],[2,7]])),
    'signal_lab': dict(title='Créer et analyser un signal',required=['frequencies','amplitudes','sample_rate','count'],optional=['phases'],
        example=dict(frequencies=[4,8],amplitudes=[1,.5],sample_rate=64,count=64)),
    'filter_design': dict(title='Concevoir et analyser un filtre',required=['cutoff_hz','sample_rate','taps'],optional=['fft_count'],
        example=dict(cutoff_hz=10,sample_rate=100,taps=31,fft_count=128)),
    'thermal_compare': dict(title='Comparer deux modèles thermiques',required=['initial','shape','ratios','steps'],optional=[],
        example=dict(initial=[0]*13+[100]+[0]*13,shape=[3,3,3],ratios=[.1,.15],steps=5)),
    'exact_integral': dict(title='Intégrer exactement un polynôme',required=['coefficients','lower','upper'],optional=[],example=dict(coefficients=[0,0,1],lower=0,upper=1)),
    'root_enclosure': dict(title='Encadrer une racine polynomiale',required=['coefficients','lower','upper'],optional=['tolerance','max_iterations'],example=dict(coefficients=[-2,0,1],lower=1,upper=2)),
    'sqrt_enclosure': dict(title='Encadrer une racine carrée',required=['value'],optional=['decimal_places'],example=dict(value='2',decimal_places=32)),
    'oscillator_reference': dict(title='Construire une référence harmonique',required=['mass','stiffness','position','velocity','duration'],optional=[],example=dict(mass=1,stiffness=4,position=1,velocity=0,duration=1)),
    'sample_study': dict(title='Étudier un échantillon',required=['values'],optional=['repetitions','seed'],
        example=dict(values=[1,2,3,4,5],repetitions=256,seed=0)),
}


def skills_catalog():
    return dict(schema=1,policy='structured_scientific_skills_v1',skills=[
        dict(id=k,version=1,**json.loads(canonical(v))) for k,v in SKILLS.items()])


def _block(id,operation,**parameters):
    return dict(id=id,operation=operation,parameters=parameters)


def _bounded_int(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:
        raise ValueError('integer outside skill budget')
    return x


def _positive(x):
    x=_number(x)
    if x<1e-12: raise ValueError('positive coefficient at least 1e-12 required')
    return x


def _power_of_two(x,lo=2,hi=128):
    _bounded_int(x,lo,hi)
    if x&(x-1): raise ValueError('power of two required')
    return x


def _ref(id,field,kind='vector'):
    return {'$ref':id,'field':field,'kind':kind}


def design_goal(goal,parameters,budget=MAX_CREDITS):
    """Compile supported goals to a preview. Never invoke a numerical solver."""
    if not isinstance(goal,str) or goal not in SKILLS or not isinstance(parameters,dict):
        raise ValueError('unsupported structured goal')
    p=json.loads(canonical(parameters))
    spec=SKILLS[goal]
    required=set(spec['required'])
    if not required<=set(p) or not set(p)<=required|set(spec['optional']):
        raise ValueError('missing or unknown goal parameters')
    checks=[]; assumptions=[]; rationale=''
    if goal=='constrained_fit':
        prepare_box(**p)
        plan=[_block('optimize','box_least_squares',**p)]
        rationale='Minimiser une fonction convexe de moindres carrés régularisés par gradient projeté.'
        checks=['optimize.objective','optimize.optimality_gap_estimate','optimize.converged']
        assumptions=['Contraintes par variable uniquement ; l’écart d’optimalité est une estimation numérique.']
    elif goal=='resource_design':
        prepare_allocation(**p)
        plan=[_block('allocate','resource_allocate',**p)]
        rationale='Programmation dynamique exacte : maximiser la valeur entière dans une capacité entière.'
        checks=['allocate.total_weight <= '+str(p['capacity']),'allocate.total_value']
        assumptions=['Chaque option est indivisible et utilisable une seule fois ; une seule contrainte de capacité.']
    elif goal=='classifier_design':
        prepare_search(**p)
        plan=[_block('train_select','dense_model_search',**p)]
        rationale='Comparer des architectures et taux d’apprentissage ; sélectionner selon l’entropie croisée de validation, puis évaluer le modèle retenu sur le test indépendant.'
        checks=['train_select.selected_candidate','train_select.test.cross_entropy','train_select.test.confusion_matrix']
        assumptions=['Les classes et les partitions sont fournies par l’utilisateur ; absence de lignes identiques ne garantit pas absence de fuite sémantique.']
    elif goal=='linear_model':
        arithmetic=p.get('arithmetic','float')
        if arithmetic not in ('float','exact'): raise ValueError('invalid arithmetic choice')
        if arithmetic=='exact':
            a,b=p['matrix'],p['rhs']
            if not isinstance(b,list) or not 1<=len(b)<=12 or not isinstance(a,list) or len(a)!=len(b) or any(not isinstance(row,list) or len(row)!=len(b) for row in a):
                raise ValueError('exact solver requires a square system through 12 unknowns')
            for row in a:
                for v in row: _rational(v)
            for v in b: _rational(v)
            plan=[_block('solve','rational_linear_system',matrix=a,rhs=b)]
            rationale='Élimination rationnelle exacte pour un système carré.'
            checks=['solve.residual = 0']
        else:
            a=_matrix(p['matrix'],128,32);b=_vector(p['rhs'],128)
            m,n=len(a),len(a[0])
            if len(b)!=m or m<n or m*n>2048: raise ValueError('unsupported system dimensions')
            op='linear_system' if m==n else 'least_squares_qr'
            plan=[_block('solve',op,matrix=a,rhs=b)]
            rationale='Pivotage pour un système carré ; QR de Householder pour un système surdéterminé.'
            checks=['solve.residual_inf et backward_error' if m==n else 'solve.residual_l2 et normal_residual_l2']
        assumptions=['Rang plein requis ; singularité et conditionnement restent à vérifier lors du calcul.']
    elif goal=='interpolate':
        points=p['points']
        if not isinstance(points,list) or not 1<=len(points)<=16 or any(not isinstance(row,list) or len(row)!=2 for row in points):
            raise ValueError('invalid interpolation points')
        xs=[_rational(row[0]) for row in points]
        for row in points: _rational(row[1])
        if len(set(xs))!=len(xs): raise ValueError('duplicate abscissa')
        plan=[_block('construct','rational_interpolate',points=points)]
        rationale='Différences divisées de Newton et vérification exacte des points.'
        checks=['construct.points_verified = '+str(len(points))]
        assumptions=['Interpolation, pas identification automatique d’une loi physique ni garantie d’extrapolation.']
    elif goal in ('exact_integral','root_enclosure'):
        a=p['coefficients']
        if not isinstance(a,list) or not 1<=len(a)<=24:
            raise ValueError('invalid coefficient count')
        coeffs=[_rational(v) for v in a]
        lo,hi=_rational(p['lower']),_rational(p['upper'])
        if goal=='root_enclosure':
            tol=_rational(p.get('tolerance','1/1000000'))
            _bounded_int(p.get('max_iterations',128),1,256)
            if not lo<hi or tol<=0 or not any(coeffs):
                raise ValueError('invalid root enclosure')
            plan=[_block('solve','rational_root_bracket',**p)]
            rationale='Dichotomie rationnelle avec signes exacts.'
            checks=['solve.width','solve.converged']
            assumptions=['Changement de signe à vérifier lors du calcul ; unicité non garantie.']
        else:
            plan=[_block('integrate','rational_definite_integral',**p)]
            rationale='Primitive polynomiale et différence rationnelle exacte.'
            checks=['integrate.integral']
            assumptions=['Coefficients en puissances croissantes ; budget rationnel borné.']
    elif goal=='sqrt_enclosure':
        if _rational(p['value'])<0: raise ValueError('negative square root input')
        _bounded_int(p.get('decimal_places',32),1,256)
        plan=[_block('enclose','certified_sqrt',**p)]
        rationale='Racine entière sur grille décimale avec bornes rationnelles.'
        checks=['enclose.lower','enclose.upper','enclose.width']
        assumptions=['Encadrement, non représentation exacte d’une valeur irrationnelle.']
    elif goal=='oscillator_reference':
        m,k,x,v,t=map(_number,(p['mass'],p['stiffness'],p['position'],p['velocity'],p['duration']))
        if min(m,k)<=0 or t<0 or not 1e-12<=k/m<=1e8 or t*math.sqrt(k/m)>1e6:
            raise ValueError('invalid oscillator reference')
        plan=[_block('reference','oscillator_analytic',**p)]
        rationale='Solution analytique d’un oscillateur harmonique idéal.'
        checks=['reference.position_m','reference.velocity_m_s','reference.final_energy_j']
        assumptions=['Système linéaire sans amortissement ni force extérieure ; unités SI.']
    elif goal=='signal_lab':
        fs=_positive(p['sample_rate']);count=_power_of_two(p['count'])
        f=_vector(p['frequencies'],16);a=_vector(p['amplitudes'],16)
        phase=_vector(p['phases'],16) if 'phases' in p else [0.]*len(f)
        if len(f)!=len(a) or len(f)!=len(phase) or any(not 0<=v<fs/2 for v in f) or math.fsum(map(abs,a))>1e6:
            raise ValueError('invalid synthesis or transfer budget')
        plan=[_block('create','signal_generate',frequencies=f,amplitudes=a,sample_rate=fs,count=count,phases=phase),
              _block('analyze','signal_spectrum',samples=_ref('create','samples'),sample_rate=fs)]
        rationale='Synthèse harmonique suivie d’une FFT sur les échantillons réellement créés.'
        checks=['analyze.peak_frequency_hz','analyze.amplitude']
        assumptions=['Échantillonnage uniforme ; fuite spectrale possible ; phases en radians.']
    elif goal=='filter_design':
        fs=_positive(p['sample_rate']);fc=_positive(p['cutoff_hz'])
        taps=_bounded_int(p['taps'],3,127)
        count=_power_of_two(p.get('fft_count',128),4,128)
        if fc>=fs/2 or taps%2==0 or taps>count: raise ValueError('invalid filter or FFT size')
        # Convolution with an impulse and zero tail pads the filter to count.
        impulse=[1.]+[0.]*(count-taps)
        plan=[_block('design','fir_lowpass',cutoff_hz=fc,sample_rate=fs,taps=taps),
              _block('pad','signal_convolve',samples=_ref('design','coefficients'),kernel=impulse),
              _block('response','signal_spectrum',samples=_ref('pad','values'),sample_rate=fs)]
        rationale='Filtre Hamming à gain continu unitaire ; réponse spectrale sur coefficients complétés de zéros.'
        checks=['design.dc_gain proche de 1','response.amplitude : spectre normalisé, pas gain brut']
        assumptions=['La convention d’amplitude FFT impose de multiplier par count aux bins DC/Nyquist et count/2 ailleurs pour obtenir le module du gain.']
    elif goal=='thermal_compare':
        shape=p['shape']
        if not isinstance(shape,list) or len(shape)!=3 or any(type(n) is not int or not 3<=n<=12 for n in shape):
            raise ValueError('invalid thermal shape')
        initial=_vector(p['initial'],512);steps=_bounded_int(p['steps'],1,512)
        ratios=_vector(p['ratios'],2)
        if len(initial)!=math.prod(shape) or steps*len(initial)>500000 or len(ratios)!=2 or ratios[0]==ratios[1] or any(not 1e-12<=r<=1/6 for r in ratios):
            raise ValueError('invalid thermal comparison')
        plan=[_block('candidate_a','heat_volume',initial=initial,shape=shape,ratio=ratios[0],steps=steps),
              _block('candidate_b','heat_volume',initial=initial,shape=shape,ratio=ratios[1],steps=steps)]
        rationale='Deux expériences indépendantes avec conditions initiales identiques.'
        checks=['minimum et maximum des deux résultats dans les bornes initiales']
        assumptions=['Bords fixes ; des ratios différents peuvent représenter des durées physiques différentes.']
    else:
        values=_vector(p['values'],128)
        if len(values)<2: raise ValueError('at least two samples required')
        repetitions=_bounded_int(p.get('repetitions',256),32,1024)
        seed=_bounded_int(p.get('seed',0),0,2**32-1)
        plan=[_block('describe','describe',values=values),
              _block('uncertainty','bootstrap_mean',values=values,repetitions=repetitions,seed=seed)]
        rationale='Statistiques descriptives et intervalle bootstrap reproductible de la moyenne.'
        checks=['describe.count','uncertainty.lower et upper']
        assumptions=['Échantillon supposé représentatif ; bootstrap percentile sans garantie de couverture.']
    plan=validate_plan(plan)
    enforce_budget(plan,budget)
    result=dict(schema=1,goal=goal,skill_version=1,plan=plan,rationale=rationale,
                assumptions=assumptions,expected_checks=checks,analysis=analyze_plan(plan),
                resources=estimate_validated(plan,budget),executed=False)
    result['sha256']=hashlib.sha256(canonical(result).encode()).hexdigest()
    return result
