"""Independent bounded registry for verified local dense models."""
import json
import math
import re
from contextlib import closing
from omega_knowledge import restore_model
from omega_workbench import canonical

LIMIT = 16


def _id(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('invalid fingerprint')
    return value


class ModelRegistry:
    def __init__(self, store):
        self.store=store
        with closing(store.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_models (id TEXT PRIMARY KEY, payload TEXT NOT NULL, source TEXT NOT NULL, operation TEXT NOT NULL)')

    def pin(self, report_sha256, operation_id):
        _id(report_sha256)
        if not isinstance(operation_id,str) or not 1<=len(operation_id)<=64:
            raise ValueError('invalid operation ID')
        for envelope in self.store.history('plan'):
            if envelope['sha256']!=report_sha256: continue
            for r in envelope['report']['results']:
                if r['id']!=operation_id or r['status']!='ok': continue
                state=r['result'].get('model'); restore_model(state)
                key=state['sha256']; payload=canonical(state)
                with closing(self.store.connect()) as db, db:
                    db.execute('BEGIN IMMEDIATE')
                    found=db.execute('SELECT payload FROM omega_models WHERE id=?',(key,)).fetchone()
                    if found:
                        if found[0]!=payload: raise ValueError('registry conflict')
                    else:
                        if db.execute('SELECT COUNT(*) FROM omega_models').fetchone()[0]>=LIMIT:
                            raise ValueError('registry full')
                        db.execute('INSERT INTO omega_models VALUES (?,?,?,?)',(key,payload,report_sha256,operation_id))
                return {'id':key}
        raise ValueError('saved model not found')

    def _read(self, row):
        key,payload,source,operation=row
        state=json.loads(payload); model=restore_model(state)
        if state['sha256']!=key: raise ValueError('registry fingerprint mismatch')
        return model,dict(id=key,source_report=source,operation=operation,architecture=list(model.widths),parameter_count=len(model.parameters))

    def list(self):
        with closing(self.store.connect()) as db:
            rows=db.execute('SELECT id,payload,source,operation FROM omega_models ORDER BY id LIMIT ?', (LIMIT,)).fetchall()
        return [self._read(r)[1] for r in rows]

    def load(self, key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT id,payload,source,operation FROM omega_models WHERE id=?',(key,)).fetchone()
        if not row: raise ValueError('registered model not found')
        return self._read(row)[0]

    def remove(self, key):
        _id(key)
        with closing(self.store.connect()) as db, db:
            if not db.execute('DELETE FROM omega_models WHERE id=?',(key,)).rowcount:
                raise ValueError('registered model not found')
        return {'removed':key}

    def predict(self, key, rows):
        if not isinstance(rows,list) or not 1<=len(rows)<=64: raise ValueError('invalid rows')
        model=self.load(key)
        probabilities=[model.predict(r) for r in rows]
        return {'id':key,'probabilities':probabilities,'predictions':[max(range(len(p)),key=p.__getitem__) for p in probabilities]}

    def compare(self, ids, rows, labels):
        if not isinstance(ids,list) or len(ids)!=2 or ids[0]==ids[1] or not isinstance(rows,list) or not 1<=len(rows)<=64 or not isinstance(labels,list) or len(rows)!=len(labels):
            raise ValueError('invalid comparison')
        models=[self.load(key) for key in ids]
        if models[0].widths[0]!=models[1].widths[0] or models[0].widths[-1]!=models[1].widths[-1]:
            raise ValueError('incompatible input or output dimensions')
        results=[]
        for key,model in zip(ids,models):
            if any(type(y) is not int or not 0<=y<model.widths[-1] for y in labels): raise ValueError('invalid class')
            p=[model.predict(r) for r in rows]
            predictions=[max(range(len(v)),key=v.__getitem__) for v in p]
            loss=math.fsum(model._graph(r,y)[0] for r,y in zip(rows,labels))/len(rows)
            results.append(dict(id=key,accuracy=sum(a==b for a,b in zip(predictions,labels))/len(rows),cross_entropy=loss,predictions=predictions))
        return {'count':len(rows),'results':results,'evaluation':'user_supplied_rows'}
