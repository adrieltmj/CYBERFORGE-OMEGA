"""Bounded dense classifier experiment with separate training and test rows."""
import math
from prometheus_deep import DenseNetwork
from omega_knowledge import export_model


def dense_evaluate(widths, train_rows, train_labels, test_rows, test_labels,
                   epochs=80, rate=.03, seed=42):
    return _dense_evaluate(widths,train_rows,train_labels,test_rows,test_labels,epochs,rate,seed)


def _dense_evaluate(widths, train_rows, train_labels, test_rows, test_labels,
                    epochs=80, rate=.03, seed=42, *, progress=None):
    if not isinstance(widths,list) or not 3<=len(widths)<=5:
        raise ValueError('expected at least one hidden layer')
    model=DenseNetwork(widths,seed=seed)
    def dataset(rows,labels):
        if not isinstance(rows,list) or not 1<=len(rows)<=64 or not isinstance(labels,list) or len(rows)!=len(labels):
            raise ValueError('invalid dataset')
        for row,label in zip(rows,labels):
            model._row(row)
            if type(label) is not int or not 0<=label<widths[-1]:
                raise ValueError('invalid class')
        return [tuple(r) for r in rows]
    train=dataset(train_rows,train_labels); test=dataset(test_rows,test_labels)
    if set(train)&set(test):
        raise ValueError('overlapping feature rows')
    if type(epochs) is not int or not 1<=epochs<=150 or epochs*len(train)*len(model.parameters)>100000:
        raise ValueError('experiment budget exceeded')
    def evaluate(m,rows,labels):
        probabilities=[m.predict(row) for row in rows]
        predicted=[max(range(widths[-1]),key=p.__getitem__) for p in probabilities]
        losses=[m._graph(row,label)[0] for row,label in zip(rows,labels)]
        return {'accuracy':sum(a==b for a,b in zip(predicted,labels))/len(labels),
                'cross_entropy':math.fsum(losses)/len(labels),'predictions':predicted}
    before=evaluate(model,train,train_labels)
    trained=model.train(train,train_labels,epochs=epochs,rate=rate,seed=seed,progress=progress)
    return {'architecture':widths[:],'parameter_count':len(trained.parameters),'epochs':epochs,'seed':seed,
            'training_before':before,'training_after':evaluate(trained,train,train_labels),
            'test':evaluate(trained,test,test_labels),'test_count':len(test),'model':export_model(trained)}
