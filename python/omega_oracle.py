"""Independent, bounded checks of recorded calculations; no solver execution."""
from fractions import Fraction
import math
import hashlib
import re
from omega_workbench import canonical,verify_report,validate_plan
from omega_operations import OPERATIONS,bind_parameters
from omega_exchange import resolve_reference

TOL=Fraction(1,10**10)
SUPPORTED=frozenset({'describe','dot','polynomial','matrix_product','matrix_product_parallel',
                     'linear_system','signal_convolve','rational_interpolate','rational_linear_system',
                     'rational_definite_integral','rational_root_bracket','certified_sqrt','oscillator_analytic'})


# Only fields actually checked may serve as trusted upstream inputs.
CHECKED_FIELDS={'describe':{'count','mean','variance'},'dot':{'dot'},
    'polynomial':{'value','derivative'},'matrix_product':{'values'},
    'matrix_product_parallel':{'values'},'linear_system':{'solution'},
    'signal_convolve':{'values'},'rational_interpolate':{'coefficients'},
    'rational_linear_system':{'solution'},
    'rational_definite_integral':{'integral'},
    'rational_root_bracket':{'lower','upper','width'},
    'certified_sqrt':{'lower','upper','width'},
    'oscillator_analytic':{'position_m','velocity_m_s','time_s','initial_energy_j','final_energy_j','angular_frequency_rad_s'}}


def _q(v,exact=False):
    if type(v) in (int,float) and -1e100<=v<=1e100:
        if exact and type(v) is not int: raise ValueError('expected exact input')
        return Fraction(v)
    if exact and isinstance(v,str) and len(v)<=2500 and re.fullmatch(r'[+-]?[0-9]+(?:/[1-9][0-9]*|\.[0-9]+)?',v):
        q=Fraction(v)
        if max(q.numerator.bit_length(),q.denominator.bit_length())<=4096: return q
    raise ValueError('invalid numeric value')


def _vec(v,limit,exact=False):
    if not isinstance(v,list) or not 1<=len(v)<=limit: raise ValueError('invalid vector')
    return [_q(x,exact) for x in v]


def _mat(v,rows,cols,exact=False):
    if not isinstance(v,list) or not 1<=len(v)<=rows: raise ValueError('invalid matrix')
    a=[_vec(r,cols,exact) for r in v]
    if any(len(r)!=len(a[0]) for r in a): raise ValueError('ragged matrix')
    return a


def _check(name,actual,expected,scale=1,exact=False):
    error=abs(actual-expected)
    bound=Fraction(0) if exact else TOL*max(Fraction(1),abs(scale))
    # Ratios can be large; do not export arbitrary exact numerators.
    return dict(check=name,status='pass' if error<=bound else 'fail',
                normalized_error=float(error/max(Fraction(1),abs(scale))),
                tolerance=0. if exact else float(TOL))


def _inner(a,b):
    if len(a)!=len(b): raise ValueError('dimension mismatch')
    terms=[x*y for x,y in zip(a,b)]
    return sum(terms,Fraction()),sum(map(abs,terms),Fraction())


def _audit(op,p,r):
    if not isinstance(r,dict): raise ValueError('invalid result')
    if op=='describe':
        x=_vec(p['values'],128);n=len(x);mean=sum(x)/n
        variance=sum((v-mean)**2 for v in x)/n
        return [_check('count',_q(r['count']),Fraction(n),exact=True),
                _check('mean',_q(r['mean']),mean,sum(map(abs,x))/n),
                _check('variance',_q(r['variance']),variance,variance)]
    if op=='dot':
        expected,scale=_inner(_vec(p['left'],128),_vec(p['right'],128))
        return [_check('dot',_q(r['dot']),expected,scale)]
    if op=='polynomial':
        c=_vec(p['coefficients'],32);x=_q(p['x'])
        terms=[a*x**i for i,a in enumerate(c)]
        deriv=[i*a*x**(i-1) for i,a in enumerate(c) if i]
        return [_check('value',_q(r['value']),sum(terms),sum(map(abs,terms))),
                _check('derivative',_q(r['derivative']),sum(deriv),sum(map(abs,deriv)))]
    if op in ('matrix_product','matrix_product_parallel'):
        a,b=_mat(p['left'],128,128),_mat(p['right'],128,128)
        if len(a[0])!=len(b) or len(a)*len(a[0])+len(b)*len(b[0])>2048 or len(a)*len(b[0])>1024:
            raise ValueError('matrix verification budget')
        out=_mat(r['values'],128,128)
        if len(out)!=len(a) or len(out[0])!=len(b[0]): raise ValueError('result shape mismatch')
        worst=Fraction(0)
        for i,row in enumerate(a):
            for j,col in enumerate(zip(*b)):
                expected,scale=_inner(row,col)
                worst=max(worst,abs(out[i][j]-expected)/max(Fraction(1),scale))
        return [_check('all_matrix_cells',worst,Fraction(0))]
    if op in ('linear_system','rational_linear_system'):
        exact=op=='rational_linear_system';limit=12 if exact else 32
        a=_mat(p['matrix'],limit,limit,exact);b=_vec(p['rhs'],limit,exact)
        x=_vec(r['solution'],limit,exact)
        if len(a)!=len(b) or len(a[0])!=len(b) or len(x)!=len(b): raise ValueError('solution shape mismatch')
        worst=Fraction(0)
        for row,target in zip(a,b):
            total,scale=_inner(row,x)
            worst=max(worst,abs(total-target)/max(Fraction(1),scale+abs(target)))
        return [_check('equation_residual',worst,Fraction(0),exact=exact)]
    if op=='signal_convolve':
        a,b=_vec(p['samples'],1024),_vec(p['kernel'],1024)
        n=len(a)+len(b)-1
        if n>1024 or len(a)*len(b)>262144: raise ValueError('convolution verification budget')
        out=_vec(r['values'],1024)
        if len(out)!=n: raise ValueError('convolution shape mismatch')
        worst=Fraction(0)
        for k in range(n):
            terms=[a[i]*b[k-i] for i in range(max(0,k-len(b)+1),min(len(a),k+1))]
            worst=max(worst,abs(out[k]-sum(terms))/max(Fraction(1),sum(map(abs,terms))))
        return [_check('direct_convolution',worst,Fraction(0))]
    if op=='rational_interpolate':
        points=_mat(p['points'],16,2,True);c=_vec(r['coefficients'],16,True)
        if len(points[0])!=2 or len(c)>len(points) or len({row[0] for row in points})!=len(points):
            raise ValueError('invalid interpolation shape')
        passed=all(sum(a*x**i for i,a in enumerate(c))==y for x,y in points)
        return [dict(check='all_interpolation_points',status='pass' if passed else 'fail',normalized_error=None,tolerance=0.)]
    if op=='rational_definite_integral':
        a=_vec(p['coefficients'],24,True)
        lo,hi=_q(p['lower'],True),_q(p['upper'],True)
        expected=sum((c*(hi**(i+1)-lo**(i+1))/(i+1) for i,c in enumerate(a)),Fraction(0))
        return [_check('exact_definite_integral',_q(r['integral'],True),expected,exact=True)]
    if op=='rational_root_bracket':
        a=_vec(p['coefficients'],24,True)
        start,end=_q(p['lower'],True),_q(p['upper'],True)
        lo,hi=_q(r['lower'],True),_q(r['upper'],True)
        tol=_q(p.get('tolerance','1/1000000'),True)
        if not any(a) or tol<=0 or not start<=lo<=hi<=end:
            raise ValueError('invalid root enclosure')
        # Direct powers independent of solver Horner evaluations.
        fl=sum((c*lo**i for i,c in enumerate(a)),Fraction(0))
        fh=sum((c*hi**i for i,c in enumerate(a)),Fraction(0))
        valid=(fl==0 if lo==hi else fl*fh<=0)
        flags=(r.get('converged') is (hi-lo<=tol) and r.get('exact_root') is (lo==hi))
        return [_check('root_enclosure',Fraction(int(valid and flags)),Fraction(1),exact=True),
                _check('bracket_width',_q(r['width'],True),hi-lo,exact=True)]
    if op=='certified_sqrt':
        q=_q(p['value'],True);digits=p.get('decimal_places',32)
        if q<0 or type(digits) is not int or not 1<=digits<=256:
            raise ValueError('invalid square root proof configuration')
        lo,hi=_q(r['lower'],True),_q(r['upper'],True)
        scale=10**digits
        grid=(lo*scale).denominator==(hi*scale).denominator==1
        valid=0<=lo<=hi and lo*lo<=q<=hi*hi and hi-lo<=Fraction(1,scale) and grid
        flags=(r.get('exact') is (lo==hi) and r.get('decimal_places')==digits)
        return [_check('square_root_grid_enclosure',Fraction(int(valid and flags)),Fraction(1),exact=True),
                _check('enclosure_width',_q(r['width'],True),hi-lo,exact=True)]
    if op=='oscillator_analytic':
        m,k,x,v,t=map(lambda name:float(_q(p[name])),('mass','stiffness','position','velocity','duration'))
        if min(m,k)<=0 or t<0 or not 1e-12<=k/m<=1e8:
            raise ValueError('invalid analytic oscillator')
        w=math.sqrt(k/m);phase=t*w
        if phase>1e6: raise ValueError('phase budget')
        # Complex phase-space rotation, independent expression of the solution.
        import cmath
        state=complex(x,v/w)*cmath.exp(complex(0,-phase))
        position=state.real;velocity=state.imag*w
        e0=.5*(k*x*x+m*v*v);e1=.5*(k*position*position+m*velocity*velocity)
        expected={'position_m':(position,abs(x)+abs(v/w)),
                  'velocity_m_s':(velocity,abs(v)+abs(w*x)),
                  'time_s':(t,t),'angular_frequency_rad_s':(w,w),
                  'initial_energy_j':(e0,e0),'final_energy_j':(e1,e1)}
        return [_check(field,_q(r[field]),Fraction(value),Fraction(scale))
                for field,(value,scale) in expected.items()]
    raise ValueError('unsupported check')


def audit_report(envelope):
    """Verify supported mathematical claims, retaining unsupported and blocked states."""
    if not verify_report(envelope): raise ValueError('report checksum mismatch')
    report=envelope['report']
    if not isinstance(report,dict) or not isinstance(report.get('results'),list): raise ValueError('invalid report')
    plan=validate_plan(report.get('plan'));results=report['results']
    if len(plan)!=len(results): raise ValueError('report length mismatch')
    prior={};states={};origins={b['id']:b['operation'] for b in plan};records=[]
    for block,r in zip(plan,results):
        key=block['id'];op=block['operation'];module=OPERATIONS[op][0]
        if not isinstance(r,dict) or r.get('id')!=key or r.get('module')!=module or r.get('status') not in ('ok','error'):
            raise ValueError('report operation mismatch')
        params={};checks=[];advice=[]
        if r['status']=='error':
            state='execution_error'
            advice=['Contrôler les dimensions, les paramètres et le budget du solveur.']
            if op in ('linear_system','rational_linear_system'):
                advice.append('Vérifier la singularité et le rang ; ne pas remplacer automatiquement les données.')
        else:
            try:
                for name,value in block['parameters'].items():
                    if isinstance(value,dict) and '$ref' in value:
                        if states.get(value['$ref'])!='pass' or value['field'] not in CHECKED_FIELDS.get(origins[value['$ref']],set()):
                            raise LookupError('upstream not independently verified')
                        value=resolve_reference(value,prior)
                    params[name]=value
                bind_parameters(op,params)
                if op not in SUPPORTED:
                    state='unsupported';advice=['Aucun contrôleur indépendant disponible pour cette opération.']
                else:
                    checks=_audit(op,params,r.get('result'))
                    state='pass' if checks and all(c['status']=='pass' for c in checks) else 'fail'
                    if state=='fail': advice=['Recalculer avec une méthode de référence et examiner les données avant utilisation.']
            except LookupError:
                state='blocked';advice=['Vérifier les résultats sources avant ce calcul.']
            except (ValueError,TypeError,ArithmeticError,KeyError):
                state='unavailable';advice=['Vérifier le format, les dimensions et les limites du contrôleur.']
            if state=='pass': prior[key]=r['result']
        states[key]=state
        records.append(dict(id=key,operation=op,status=state,checks=checks,advice=advice))
    summary={s:sum(r['status']==s for r in records) for s in ('pass','fail','unsupported','blocked','unavailable','execution_error')}
    output=dict(schema=1,policy='independent_rational_checks_v1',report_sha256=envelope['sha256'],
                records=records,summary=summary,all_operations_checked_and_pass=summary['pass']==len(records),
                limitation='Checks cover selected numerical claims only; not scientific certification.')
    output['sha256']=hashlib.sha256(canonical(output).encode()).hexdigest()
    return output


def audit_saved(store,report_sha256):
    if not isinstance(report_sha256,str) or not re.fullmatch('[0-9a-f]{64}',report_sha256):
        raise ValueError('invalid report fingerprint')
    for report in reversed(store.history('plan')):
        if report['sha256']==report_sha256: return audit_report(report)
    raise ValueError('report not retained')
