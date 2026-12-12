"""Fail-closed source/merged manifest policy audit; no Android build required."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

A='{http://schemas.android.com/apk/res/android}'
MAIN='com.omega.studio.MainActivity'
DOMAINS={'root','file','database','sharedpref','external','device_root','device_file','device_database','device_sharedpref'}

def audit(manifest,network,extraction):
    root=ET.parse(manifest).getroot()
    if root.tag!='manifest':raise ValueError('invalid manifest')
    permissions=[e.get(A+'name') for e in root if e.tag.startswith('uses-permission')]
    if permissions!=['android.permission.INTERNET']:raise ValueError('permission set changed')
    if root.findall('instrumentation') or root.findall('uses-sdk') and any(e.get(A+'targetSdkVersion')=='0' for e in root.findall('uses-sdk')):
        raise ValueError('unexpected instrumentation or target')
    app=root.find('application')
    if app is None:raise ValueError('application missing')
    for attr,value in {'allowBackup':'false','fullBackupContent':'false',
                       'networkSecurityConfig':'@xml/network_security_config',
                       'dataExtractionRules':'@xml/data_extraction_rules'}.items():
        if app.get(A+attr)!=value:raise ValueError('application policy changed: '+attr)
    if app.get(A+'debuggable')=='true' or app.get(A+'usesCleartextTraffic')=='true':
        raise ValueError('insecure application flags')
    exported=[]
    for component in app:
        if component.tag not in {'activity','activity-alias','service','receiver','provider'}:continue
        name=component.get(A+'name','')
        if name.startswith('.'):name='com.omega.studio'+name
        elif '.' not in name:name='com.omega.studio.'+name
        exp=component.get(A+'exported')
        if exp not in ('true','false'):raise ValueError('explicit exported setting required')
        if exp=='true':
            exported.append(name)
            if component.tag!='activity' or name!=MAIN:raise ValueError('unexpected exported component')
            filters=component.findall('intent-filter')
            if len(filters)!=1 or list(filters[0].findall('data')):raise ValueError('unexpected launcher filter')
            actions={x.get(A+'name') for x in filters[0].findall('action')}
            cats={x.get(A+'name') for x in filters[0].findall('category')}
            if actions!={'android.intent.action.MAIN'} or cats!={'android.intent.category.LAUNCHER'}:
                raise ValueError('unexpected launcher intent')
    if exported!=[MAIN]:raise ValueError('launcher identity changed')
    net=ET.parse(network).getroot()
    if net.tag!='network-security-config' or [x.tag for x in net]!=['base-config','domain-config']:
        raise ValueError('unexpected network policy')
    base,domain=list(net)
    if base.attrib!={'cleartextTrafficPermitted':'false'} or len(base):
        raise ValueError('unsafe base network policy')
    if domain.attrib!={'cleartextTrafficPermitted':'true'} or len(domain)!=1:
        raise ValueError('unsafe cleartext exception')
    entry=domain[0]
    if entry.tag!='domain' or entry.attrib!={'includeSubdomains':'false'} or (entry.text or '').strip()!='127.0.0.1':
        raise ValueError('cleartext must be loopback only')
    rules=ET.parse(extraction).getroot()
    if rules.tag!='data-extraction-rules' or [x.tag for x in rules]!=['cloud-backup','device-transfer']:
        raise ValueError('backup rules missing')
    for group in rules:
        if len(group)!=len(DOMAINS) or {x.get('domain') for x in group}!=DOMAINS:
            raise ValueError('incomplete backup exclusion')
        if any(x.tag!='exclude' or x.attrib!={'domain':x.get('domain'),'path':'.'} for x in group):
            raise ValueError('unexpected backup inclusion')
    return {'permissions':permissions,'exported_components':exported,'cleartext':'127.0.0.1 only',
            'backup_policy':'excluded','runtime_verified':False}

if __name__=='__main__':
    import json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,default=Path(__file__).parent/'app/src/main/AndroidManifest.xml')
    base=Path(__file__).parent/'app/src/main/res/xml'
    p.add_argument('--network',type=Path,default=base/'network_security_config.xml')
    p.add_argument('--extraction',type=Path,default=base/'data_extraction_rules.xml')
    a=p.parse_args()
    print(json.dumps(audit(a.manifest,a.network,a.extraction),indent=2))
