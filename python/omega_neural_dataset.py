"""Bounded local dataset preparation, immutable manifests and held-out tests."""
import json
import unicodedata
from contextlib import closing
from collections import defaultdict
from omega_genesis import _hash,_id,_text
from omega_workbench import canonical
from prometheus_math import finite
from prometheus_deep import DenseNetwork
from omega_prometheus_extreme import prepare_training,_metrics
from omega_cpu_policy import check_admission

LIMIT=12
MAX_INPUT=48000
MAX_RECORD=160000
POLICY='local_dataset_split_v1'

def _document(value):
    if not isinstance(value,str) or len(value.encode())>4096:
        raise ValueError('invalid document size')
    if any(unicodedata.category(c)=='Cc' and c not in '\n\r\t' for c in value):
        raise ValueError('invalid document control character')
    # Preserve paragraph and word boundaries; no lowercasing of stored text.
    text=unicodedata.normalize('NFC',value.replace('\r\n','\n').replace('\r','\n')).strip()
    if not text or len(text.encode())>4096:raise ValueError('empty or oversized document')
    return text

def _text_key(text):
    return ' '.join(text.casefold().split())

def _split(rows,seed,kind):
    groups=defaultdict(list)
    for r in rows:groups[r['label'] if kind=='numeric' else 0].append(r)
    parts={k:[] for k in ('train','validation','test')}
    for label,group in sorted(groups.items()):
        if len(group)<3:raise ValueError('at least three unique rows per class or text corpus')
        group=sorted(group,key=lambda r:(_hash([seed,r]),canonical(r)))
        hold=max(1,len(group)*15//100)
        parts['validation'].extend(group[:hold]);parts['test'].extend(group[hold:2*hold])
        parts['train'].extend(group[2*hold:])
    # Independent deterministic ordering within each partition.
    for k,rows in parts.items():parts[k]=sorted(rows,key=lambda r:(_hash([seed,k,r]),canonical(r)))
    return parts

def prepare_dataset(spec):
    if not isinstance(spec,dict) or set(spec)!={'title','kind','source','license','seed','rows'}:
        raise ValueError('invalid dataset schema')
    if len(canonical(spec).encode())>MAX_INPUT:raise ValueError('dataset input byte budget')
    kind=spec['kind'];seed=spec['seed']
    if kind not in ('numeric','text') or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError('invalid corpus type or seed')
    title=_text(spec['title'],160);source=_text(spec['source'],512);license=_text(spec['license'],256)
    data=spec['rows']
    if not isinstance(data,list) or not 3<=len(data)<=128:raise ValueError('invalid dataset row count')
    original=[];unique={};width=None
    for row in data:
        if kind=='numeric':
            if not isinstance(row,dict) or set(row)!={'features','label'}:raise ValueError('invalid numeric row')
            x,y=row['features'],row['label']
            if not isinstance(x,list) or not 1<=len(x)<=16 or type(y) is not int or not 0<=y<16:
                raise ValueError('invalid feature shape or label')
            if width is None:width=len(x)
            if len(x)!=width:raise ValueError('ragged features')
            x=[finite(v) for v in x]
            if any(abs(v)>10 for v in x):raise ValueError('features must be scaled to [-10,10]')
            x=[0. if v==0 else v for v in x];r=dict(features=x,label=y);key=canonical(x)
            if key in unique and unique[key]['label']!=y:
                raise ValueError('conflicting labels on identical features')
        else:
            r=_document(row);key=_text_key(r)
        original.append(r)
        # Deterministic representative for text duplicates differing in case/spacing.
        if key not in unique or canonical(r)<canonical(unique[key]):unique[key]=r
    rows=list(unique.values())
    labels=sorted({r['label'] for r in rows}) if kind=='numeric' else []
    if kind=='numeric' and (len(labels)<2 or labels!=list(range(len(labels)))):
        raise ValueError('at least two contiguous zero-based classes required')
    parts=_split(rows,seed,kind)
    normalized=dict(title=title,kind=kind,source=source,license=license,seed=seed,rows=original)
    if len(canonical(normalized).encode())>MAX_INPUT:raise ValueError('normalized dataset byte budget')
    body=dict(schema=1,policy=POLICY,specification=normalized,source_sha256=_hash(normalized),
              partitions=parts,partition_sha256={k:_hash(v) for k,v in parts.items()},
              counts={k:len(v) for k,v in parts.items()},duplicates_removed=len(original)-len(rows),
              feature_width=width,classes=labels,
              local_dense_compatible=kind=='numeric' and 2<=len(parts['train'])<=64 and 2<=len(parts['validation'])<=32 and len(parts['test'])<=32,
              provenance_verified=False,license_verified=False,semantic_leakage_checked=False)
    record=dict(**body,id=_hash(body))
    if len(canonical(record).encode())>MAX_RECORD:raise ValueError('dataset manifest byte budget')
    return record

def validate_dataset(record):
    if not isinstance(record,dict) or len(canonical(record).encode())>MAX_RECORD or 'specification' not in record:
        raise ValueError('invalid corpus record')
    rebuilt=prepare_dataset(record['specification'])
    if canonical(rebuilt)!=canonical(record):raise ValueError('corpus manifest mismatch')
    return record

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_RECORD:raise ValueError('corpus storage budget')
    r=validate_dataset(json.loads(raw))
    if r['id']!=key or canonical(r)!=raw:raise ValueError('corpus storage identity mismatch')
    return r

def audit_datasets(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_neural_dataset'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_neural_dataset LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('corpus retention exceeded')
    for key,raw in rows:_read(key,raw)
    return len(rows)

def training_spec(record,settings):
    validate_dataset(record)
    if not record['local_dense_compatible']:raise ValueError('corpus not compatible with local dense trainer')
    if not isinstance(settings,dict) or set(settings)!={'widths','seed','shuffle_seed','epochs','batch_size','rate'}:
        raise ValueError('invalid training settings')
    w=settings['widths']
    if not isinstance(w,list) or len(w)<2 or w[0]!=record['feature_width'] or w[-1]!=len(record['classes']):
        raise ValueError('architecture does not match corpus')
    p=prepare_training(dict(settings,train=record['partitions']['train'],validation=record['partitions']['validation']))
    return dict(dataset_id=record['id'],training=p,test_rows=len(record['partitions']['test']),test_included_in_training=False)

class DatasetStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_neural_dataset (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def register(self,spec,expected_id,confirm):
        if confirm is not True:raise ValueError('explicit dataset registration required')
        r=prepare_dataset(spec);key=_id(expected_id)
        if r['id']!=key:raise ValueError('dataset changed after preview')
        raw=canonical(r)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_datasets(db)
            old=db.execute('SELECT payload FROM omega_neural_dataset WHERE id=?',(key,)).fetchone()
            if old is None:
                if count>=LIMIT:raise ValueError('dataset registry full')
                db.execute('INSERT INTO omega_neural_dataset VALUES (?,?)',(key,raw))
            elif old[0]!=raw:raise ValueError('dataset identity conflict')
        return dict(id=key,registered=True,duplicate=old is not None)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_neural_dataset WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('dataset not found')
        return _read(key,row[0])
    def history(self):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');audit_datasets(db)
            rows=db.execute('SELECT id,payload FROM omega_neural_dataset ORDER BY id').fetchall()
        return dict(records=[dict(id=k,title=r['specification']['title'],kind=r['specification']['kind'],
                                  counts=r['counts'],local_dense_compatible=r['local_dense_compatible'])
                             for k,raw in rows for r in [_read(k,raw)]],capacity=LIMIT)
    def remove(self,key,confirm):
        _id(key)
        if confirm is not True:raise ValueError('explicit dataset removal required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_neural_dataset WHERE id=?',(key,)).rowcount:
                raise ValueError('dataset not found')
        return dict(removed=key,backups_removed=False)
    def test(self,neural,tuner,key,artifact_id,confirm):
        if confirm is not True:raise ValueError('explicit test authorization required')
        r=self.get(key);a=neural.get(artifact_id)
        if not r['local_dense_compatible'] or not a['training_complete']:
            raise ValueError('complete compatible model required')
        if a['training_data_sha256']!=r['partition_sha256']['train'] or a['validation_data_sha256']!=r['partition_sha256']['validation']:
            raise ValueError('artifact not bound to dataset partitions')
        if a['widths'][0]!=r['feature_width'] or a['widths'][-1]!=len(r['classes']):
            raise ValueError('artifact architecture mismatch')
        model=DenseNetwork(a['widths']);model.parameters=a['weights'][:]
        metrics=_metrics(model,r['partitions']['test'],lambda:check_admission(tuner.snapshot()))
        report=dict(schema=1,dataset_id=key,artifact_sha256=artifact_id,
                    test_sha256=r['partition_sha256']['test'],metrics=metrics,
                    weight_updates=False,independent_validation=False,provenance_verified=False,
                    limitation='Exact row-disjoint test partition. Test contents are accessible and repeated tests can cause selection leakage. Artifact hashes are not proof of training provenance.')
        report['sha256']=_hash(report)
        return report
