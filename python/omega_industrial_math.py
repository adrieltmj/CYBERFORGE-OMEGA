"""Independent numerical identities for the bounded NEWTON catalogue.

Explicit offline acceptance only; no persistent state or external libraries.
"""
import copy
import json
import math
from fractions import Fraction
from omega_newton_check import audit_newton


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _near(actual,target,atol=1e-10,rtol=1e-10):
    _require(type(actual) in (int,float) and math.isfinite(actual)
             and abs(actual-target)<=atol+rtol*abs(target),'numeric mismatch')


def _vector(actual,expected,**kwargs):
    _require(isinstance(actual,list) and len(actual)==len(expected),'vector shape')
    for a,b in zip(actual,expected):
        _near(a,b,**kwargs)


def _matrix(actual,expected,**kwargs):
    _require(isinstance(actual,list) and len(actual)==len(expected),'matrix shape')
    for a,b in zip(actual,expected):
        _vector(a,b,**kwargs)


def _transpose(a):
    return [list(row) for row in zip(*a)]


def _product(a,b):
    _require(bool(a) and bool(b) and all(len(r)==len(b) for r in a),'product shape')
    return [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]


def _identity(n):
    return [[int(i==j) for j in range(n)] for i in range(n)]


def _exact_poly(coefficients,x,derivative=0):
    x=Fraction(x)
    return sum((Fraction(c)*math.prod(range(i-derivative+1,i+1))*x**(i-derivative)
                for i,c in enumerate(coefficients) if i>=derivative),Fraction(0))


def _polynomials(run):
    for coeff,x in (([3,-2,7,-4],Fraction(3,8)),([1,0,-3,0,2],Fraction(-5,4)),
                    ([0],Fraction(0)),([5,-2,1],Fraction(2))):
        p={'coefficients':coeff,'x':float(x)}
        a=run('polynomial',p)
        b=run('polynomial_derivatives',p)
        exact=run('exact_polynomial',{'coefficients':coeff,'numerator':x.numerator,
                                     'denominator':x.denominator})
        for k,d in (('value',0),('derivative',1)):
            target=_exact_poly(coeff,x,d)
            _near(a[k],float(target))
            _near(b[k],float(target))
            _require(Fraction(exact[k])==target,'exact polynomial mismatch')
        _near(b['second_derivative'],float(_exact_poly(coeff,x,2)))


def _linear_systems(run):
    a=[[0,2,1],[3,1,-1],[1,-1,4]]
    targets=[[2,-1,3],[-3,2,1]]
    rhs=[[sum(v*w for v,w in zip(row,x)) for row in a] for x in targets]
    many=run('linear_system_many',{'matrix':a,'right_sides':rhs})
    _matrix(many['solutions'],targets)
    for b,x in zip(rhs,targets):
        r=run('linear_system',{'matrix':a,'rhs':b})
        _vector(r['solution'],x)
        _vector([math.fsum(v*w for v,w in zip(row,r['solution'])) for row in a],b)
        # Simultaneous scaling must not change the solution.
        s=run('linear_system',{'matrix':[[10*v for v in row] for row in a],
                               'rhs':[10*v for v in b]})
        _vector(s['solution'],x)


def _least_squares(run):
    a=[[1,-1],[1,0],[1,1],[1,2]]
    b=[1,2,2,5]
    x=run('least_squares',{'matrix':a,'rhs':b})['solution']
    residual=[math.fsum(v*w for v,w in zip(row,x))-y for row,y in zip(a,b)]
    _vector([math.fsum(v*w for v,w in zip(col,residual)) for col in zip(*a)],[0,0])


def _eigen(run):
    a=[[4,1,2],[1,3,0],[2,0,5]]
    r=run('symmetric_eigen',{'matrix':a})
    v,l=r['eigenvectors'],r['eigenvalues']
    _matrix(_product(a,v),[[x*l[j] for j,x in enumerate(row)] for row in v])
    _matrix(_product(_transpose(v),v),_identity(3))
    _near(math.fsum(l),12)
    _near(math.fsum(x*x for x in l),math.fsum(x*x for row in a for x in row))


def _svd(run):
    for a,rank in (([[1,2],[2,4],[3,6]],1),([[1,2,3],[0,1,2]],2),
                   ([[0,0],[0,0]],0)):
        r=run('compact_svd',{'matrix':a})
        _require(r['rank']==rank,'rank mismatch')
        u,s,vt=r['u'],r['singular_values'],r['vt']
        _require(len(s)==rank and all(x>0 for x in s),'singular value count')
        _require(all(x>=y for x,y in zip(s,s[1:])),'singular value ordering')
        if rank:
            _matrix(_product([[x*s[j] for j,x in enumerate(row)] for row in u],vt),a)
            _matrix(_product(_transpose(u),u),_identity(rank))
            _matrix(_product(vt,_transpose(vt)),_identity(rank))
        else:
            _require(u==[[] for _ in a] and vt==[],'zero rank factors')
        p=run('pseudo_inverse',{'matrix':a})['values']
        ap,pa=_product(a,p),_product(p,a)
        _matrix(_product(ap,a),a)
        _matrix(_product(pa,p),p)
        _matrix(ap,_transpose(ap))
        _matrix(pa,_transpose(pa))


def _interpolation(run):
    x=[-2,0,1,4]
    y=[3*v+2 for v in x]
    p=[-2,-1,.5,4]
    for name in ('linear_interpolate','natural_cubic_spline'):
        r=run(name,{'x':x,'y':y,'points':p})
        _vector(r['predictions'],[3*v+2 for v in p])
        _near(r['integral'],30)
        if name=='natural_cubic_spline':
            _vector(r['derivatives'],[3]*len(p))
            _vector(r['knot_second_derivatives'],[0]*len(x))


def _quadrature(run):
    a=[1,0,0,0,1]
    exact=1.2
    coarse=run('polynomial_integral',{'coefficients':a,'lower':0,'upper':1,'intervals':4})
    fine=run('polynomial_integral',{'coefficients':a,'lower':0,'upper':1,'intervals':8})
    e0,e1=abs(coarse['integral']-exact),abs(fine['integral']-exact)
    _require(e1>0 and e1<e0,'Simpson refinement')
    _near(e0/e1,16,atol=1e-5,rtol=0)
    r=run('adaptive_integral',{'coefficients':a,'lower':0,'upper':1,'tolerance':1e-8})
    _require(r['converged'] is True,'adaptive convergence')
    _near(r['integral'],exact,atol=1e-8)


def _probability(run):
    n=12
    p=Fraction(3,8)
    mass=[Fraction(math.comb(n,k))*p**k*(1-p)**(n-k) for k in range(n+1)]
    for k in (0,1,6,12):
        r=run('binomial_probability',{'trials':n,'successes':k,'probability':float(p)})
        _near(r['pmf'],float(mass[k]),atol=1e-13)
        _near(r['cdf'],float(sum(mass[:k+1])),atol=1e-13)
        _near(r['survival'],float(sum(mass[k+1:])),atol=1e-13)
        _near(r['cdf']+r['survival'],1)
    for k in (0,3,12):
        r=run('poisson_probability',{'rate':3,'count':k})
        target=math.exp(-3)*3**k/math.factorial(k)
        _near(r['pmf'],target,atol=1e-13)
        _near(r['cdf']+r['survival'],1)


def _optimization(run):
    a=[[4,1],[1,3]]
    b=[3,2]
    x=run('quadratic_minimize',{'matrix':a,'rhs':b})
    _require(x['converged'] is True,'quadratic convergence')
    _vector([sum(v*w for v,w in zip(row,x['solution'])) for row in a],b)
    r=run('box_quadratic_minimize',{'matrix':a,'rhs':b,'lower':[0,0],'upper':[.5,2]})
    _require(r['converged'] is True,'box convergence')
    _vector(r['solution'],[.5,.5],atol=1e-8)
    g=[sum(v*w for v,w in zip(row,r['solution']))-y for row,y in zip(a,b)]
    _require(g[0]<=1e-8,'upper-bound KKT sign')
    _near(g[1],0,atol=1e-8)


def _poisson_grid(run):
    # Exact discrete solution u(i,j)=i²+j², with -Laplacian(u)=-4.
    n=5
    expected=[[i*i+j*j for j in range(n)] for i in range(n)]
    boundary=[[expected[i][j] if i in (0,n-1) or j in (0,n-1) else 0
               for j in range(n)] for i in range(n)]
    source=[[-4 if 0<i<n-1 and 0<j<n-1 else 0 for j in range(n)] for i in range(n)]
    r=run('poisson_grid',{'boundary':boundary,'source':source,'tolerance':1e-8})
    _require(r['converged'] is True,'Poisson convergence')
    _matrix(r['values'],expected,atol=1e-7)
    u=r['values']
    for i in range(1,n-1):
        for j in range(1,n-1):
            _near(4*u[i][j]-u[i-1][j]-u[i+1][j]-u[i][j-1]-u[i][j+1],-4,atol=1e-8)


SCENARIOS=(_polynomials,_linear_systems,_least_squares,_eigen,_svd,
           _interpolation,_quadrature,_probability,_optimization,_poisson_grid)


def audit_industrial_math(operations,run_plan,verify_report):
    base=audit_newton(operations,run_plan,verify_report)
    rows=[]
    calls=0
    def run(name,parameters):
        nonlocal calls
        calls+=1
        plan=[{'id':'industrial-reference','operation':name,'parameters':copy.deepcopy(parameters)}]
        report=run_plan(plan)
        _require(verify_report(report),'report integrity')
        _require(report['report']['plan']==plan,'report plan mismatch')
        records=report['report']['results']
        _require(len(records)==1 and records[0]['module']=='NEWTON'
                 and records[0]['status']=='ok','scientific operation failed')
        return records[0]['result']
    for scenario in SCENARIOS:
        errors=[]
        try:
            scenario(run)
        except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,OSError) as exc:
            errors.append(type(exc).__name__+': '+str(exc)[:180])
        rows.append({'name':scenario.__name__[1:],'passed':not errors,'errors':errors})
    return {'schema':1,'scope':'industrial_math_acceptance','analytic_references':base,
            'identity_scenarios':rows,'additional_solver_calls':calls,
            'passed':base['passed'] and all(r['passed'] for r in rows),
            'domain_wide_accuracy_certified':False,'industrial_certification':False}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan,verify_report
    result=audit_industrial_math(OPERATIONS,run_plan,verify_report)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
