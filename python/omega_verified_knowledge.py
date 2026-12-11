"""Bounded recall of independently checked local scientific claims."""
from omega_oracle import audit_report,SUPPORTED
from omega_workbench import verify_report

def verified_search(store,operation,limit=10):
    if not isinstance(operation,str) or operation not in SUPPORTED:
        raise ValueError('operation has no supported independent checker')
    if type(limit) is not int or not 1<=limit<=16:
        raise ValueError('invalid result limit')
    found=[];seen=set();audited=0
    for envelope in reversed(store.history('plan')):
        if not verify_report(envelope):
            raise ValueError('invalid retained report')
        fingerprint=envelope['sha256']
        if fingerprint in seen: continue
        seen.add(fingerprint)
        if not any(b.get('operation')==operation for b in envelope['report']['plan']):
            continue
        if audited>=8: break
        result=audit_report(envelope);audited+=1
        for record in result['records']:
            if record['operation']==operation and record['status']=='pass':
                found.append(dict(report_sha256=fingerprint,operation_id=record['id'],
                                  operation=operation,oracle_sha256=result['sha256'],
                                  checks=record['checks']))
                if len(found)>=limit: break
        if len(found)>=limit: break
    return dict(operation=operation,matches=found,audited_reports=audited,
                max_audited_reports=8,scope='recent_retained_reports_selected_claims_only',
                exhaustive=False)
