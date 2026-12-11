"""Bounded, process-local observations of registered scientific calculations."""
from collections import deque
import math
from contextlib import contextmanager
from threading import Lock
from time import monotonic


class EventJournal:
    """Record bounded metadata and local sampled solver states; never user identifiers."""
    CAPACITY = 128

    def __init__(self):
        self._events = deque(maxlen=self.CAPACITY)
        self._lock = Lock()
        self._physics = deque(maxlen=64)
        self._physics_sequence = 0
        self._training = deque(maxlen=self.CAPACITY)
        self._training_sequence = 0
        self._flows = deque(maxlen=self.CAPACITY)
        self._flow_sequence = 0
        self._sequence = 0
        self._run = 0
        self._started = monotonic()

    def _append(self, kind, run, **fields):
        with self._lock:
            self._sequence += 1
            self._events.append(dict(sequence=self._sequence, run=run, kind=kind,
                                     elapsed_ms=round((monotonic()-self._started)*1000, 3), **fields))

    @contextmanager
    def plan(self, source, count):
        if source not in ('direct', 'queue') or type(count) is not int or not 1 <= count <= 16:
            raise ValueError('invalid event source or count')
        with self._lock:
            self._run += 1
            run = self._run
        self._append('plan_started', run, source=source, count=count)
        try:
            yield run
        except Exception:
            self._append('plan_failed', run)
            raise

    def operation(self, run, index, module, operation, status=None):
        if status is None:
            self._append('operation_started', run, index=index, module=module, operation=operation)
        else:
            self._append('operation_finished', run, index=index, module=module,
                         operation=operation, status=status)

    def computed(self, run, errors):
        self._append('plan_computed', run, errors=errors)

    def transfer(self, run, source_index, source_module, target_index,
                 target_module, shape, status, elements):
        """Record metadata only, without field names, IDs or numeric values."""
        if (shape not in ('scalar','vector','matrix') or status not in ('ok','error')
                or not 1 <= source_index < target_index <= 16
                or type(elements) is not int or not 0 <= elements <= 256
                or (status == 'ok') != (elements > 0)):
            raise ValueError('invalid transfer observation')
        with self._lock:
            self._flow_sequence += 1
            self._flows.append(dict(sequence=self._flow_sequence,run=run,
                source_index=source_index,source_module=source_module,
                target_index=target_index,target_module=target_module,
                shape=shape,status=status,elements=elements,
                elapsed_ms=round((monotonic()-self._started)*1000,3)))

    def training_epoch(self,run,index,epoch,total,loss):
        if (type(epoch) is not int or type(total) is not int or not 1<=epoch<=total<=300
                or type(index) is not int or not 1<=index<=16
                or not math.isfinite(loss) or loss<0):
            raise ValueError('invalid training observation')
        with self._lock:
            self._training_sequence+=1
            self._training.append(dict(sequence=self._training_sequence,run=run,index=index,
                epoch=epoch,total=total,loss=loss,elapsed_ms=round((monotonic()-self._started)*1000,3)))

    def physics_frame(self,run,index,operation,step,total,values):
        """Copy a sampled numeric state, including reused solver buffers."""
        if (operation not in ('heat_grid','heat_diffusion','wave_line','oscillator','damped_oscillator')
                or type(index) is not int or not 1<=index<=16
                or type(step) is not int or type(total) is not int or not 0<=step<=total<=4096 or total<1):
            raise ValueError('invalid simulation frame')
        def row(v,low,high):
            if not isinstance(v,list) or not low<=len(v)<=high or any(type(x) not in (int,float) or not math.isfinite(x) for x in v):
                raise ValueError('invalid simulation state')
            return tuple(v)
        if operation=='heat_grid':
            if not isinstance(values,list) or not 3<=len(values)<=16:
                raise ValueError('invalid simulation grid')
            state=tuple(row(v,3,16) for v in values)
            if any(len(v)!=len(state[0]) for v in state):
                raise ValueError('ragged simulation grid')
        elif operation in ('oscillator','damped_oscillator'):
            state=row(values,2,2)
        else:
            state=row(values,3,128)
        with self._lock:
            self._physics_sequence+=1
            self._physics.append(dict(sequence=self._physics_sequence,run=run,index=index,
                operation=operation,step=step,total=total,values=state,
                elapsed_ms=round((monotonic()-self._started)*1000,3)))

    def snapshot(self):
        with self._lock:
            return dict(schema=1, capacity=self.CAPACITY,
                        dropped=self._sequence-len(self._events),
                        events=[dict(event) for event in self._events],
                        flows=[dict(flow) for flow in self._flows],
                        flow_dropped=self._flow_sequence-len(self._flows),
                        training=[dict(t) for t in self._training],
                        training_dropped=self._training_sequence-len(self._training),
                        physics=[dict(p) for p in self._physics],
                        physics_dropped=self._physics_sequence-len(self._physics))
