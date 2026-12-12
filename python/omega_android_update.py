"""Conservative local APK update assessment, not an installer or signature engine."""
import json
import re

SHA=re.compile(r'[0-9a-f]{64}')
PACKAGE='com.omega.studio'
MAX_BYTES=256*1024**2

def _digest(value):
    if not isinstance(value,str) or not SHA.fullmatch(value):raise ValueError('invalid SHA-256')
    return value

def _identity(v):
    if not isinstance(v,dict) or set(v)!={'package','version','signers'}:raise ValueError('invalid package identity')
    if not isinstance(v['package'],str) or not 1<=len(v['package'])<=200:raise ValueError('invalid package')
    if type(v['version']) is not int or not 1<=v['version']<=2**63-1:raise ValueError('invalid version code')
    s=v['signers']
    if not isinstance(s,list) or not 1<=len(s)<=8:raise ValueError('invalid signers')
    s=[_digest(x) for x in s]
    if len(set(s))!=len(s):raise ValueError('duplicate signer')
    return v['package'],v['version'],set(s)

def assess(installed,candidate,device,expected_sha256):
    package,version,signers=_identity(installed)
    if package!=PACKAGE:raise ValueError('unexpected installed package')
    if not isinstance(candidate,dict) or set(candidate)!={'identity','sha256','bytes','min_sdk','abis'}:
        raise ValueError('invalid APK evidence')
    p,v,s=_identity(candidate['identity'])
    actual=_digest(candidate['sha256']);expected=_digest(expected_sha256)
    n=candidate['bytes'];minimum=candidate['min_sdk']
    if type(n) is not int or not 1<=n<=MAX_BYTES:raise ValueError('APK size limit exceeded')
    if type(minimum) is not int or not 1<=minimum<=1000:raise ValueError('invalid minimum SDK')
    if not isinstance(device,dict) or set(device)!={'sdk','abis'} or type(device['sdk']) is not int or not 1<=device['sdk']<=1000:
        raise ValueError('invalid device')
    def abis(values):
        if not isinstance(values,list) or not 1<=len(values)<=16 or any(not isinstance(x,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,32}',x) for x in values):
            raise ValueError('invalid ABIs')
        return set(values)
    supported=abis(device['abis']);included=abis(candidate['abis'])
    checks={'package':p==package,'newer_version':v>version,'same_signer':s==signers,
            'sha256':actual==expected,'android_sdk':minimum<=device['sdk'],'architecture':bool(supported&included)}
    return dict(schema=1,state='eligible_for_system_installation' if all(checks.values()) else 'rejected',
                checks=checks,installed_version=version,candidate_version=v,
                installation_performed=False,platform_verification_required=True)

def assess_json(text):
    if not isinstance(text,str) or len(text)>16384:raise ValueError('invalid update request')
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate key')
            d[k]=v
        return d
    data=json.loads(text,object_pairs_hook=unique)
    if not isinstance(data,dict) or set(data)!={'installed','candidate','device','expected_sha256'}:raise ValueError('invalid request')
    return json.dumps(assess(**data),sort_keys=True)
