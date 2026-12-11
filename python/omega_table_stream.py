"""Bounded ordered event-time windows with portable verified checkpoints."""
import hashlib
from omega_table import _canonical

MAX_BATCH = 128
MAX_EVENTS = 1_000_000
MAX_TIMESTAMP = 10**15
MAX_VALUE = 10**9
MAX_WINDOW = 86_400_000


def _integer(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:
        raise ValueError('invalid stream integer')
    return x


def _seal(body):
    return dict(body,sha256=hashlib.sha256(_canonical(body)).hexdigest())


def _restore(checkpoint,width):
    fields = {'schema','format','window_ms','next_sequence','last_timestamp_ms',
              'closed_events','open_window','finished','sha256'}
    if not isinstance(checkpoint,dict) or set(checkpoint)!=fields:
        raise ValueError('invalid stream checkpoint envelope')
    body = {k:v for k,v in checkpoint.items() if k!='sha256'}
    if (type(body['schema']) is not int or body['schema']!=1
            or body['format']!='athena_event_windows'
            or type(body['window_ms']) is not int or body['window_ms']!=width
            or type(body['finished']) is not bool
            or _seal(body)['sha256']!=checkpoint['sha256']):
        raise ValueError('stream checkpoint integrity or settings mismatch')
    seq = _integer(body['next_sequence'],0,MAX_EVENTS)
    closed = _integer(body['closed_events'],0,seq)
    last = body['last_timestamp_ms']
    if seq:
        _integer(last,0,MAX_TIMESTAMP)
    elif last is not None:
        raise ValueError('unexpected timestamp in empty stream')
    window = body['open_window']
    if window is None:
        if closed!=seq or (seq and not body['finished']):
            raise ValueError('missing open window')
    else:
        if (not seq or body['finished'] or not isinstance(window,dict)
                or set(window)!={'start_ms','row_count','non_null_count','sum','minimum','maximum'}):
            raise ValueError('invalid open window')
        start = _integer(window['start_ms'],0,MAX_TIMESTAMP)
        count = _integer(window['row_count'],1,seq)
        n = _integer(window['non_null_count'],0,count)
        total = _integer(window['sum'],-n*MAX_VALUE,n*MAX_VALUE)
        if start!=last//width*width or count+closed!=seq:
            raise ValueError('window checkpoint count or timestamp mismatch')
        if n:
            lo = _integer(window['minimum'],-MAX_VALUE,MAX_VALUE)
            hi = _integer(window['maximum'],lo,MAX_VALUE)
            if (not n*lo<=total<=n*hi or (n==1 and lo!=hi)
                    or (n>=2 and not (n-1)*lo+hi<=total<=lo+(n-1)*hi)):
                raise ValueError('inconsistent window extrema or sum')
        elif window['minimum'] is not None or window['maximum'] is not None:
            raise ValueError('unexpected extrema for null window')
        body['open_window'] = dict(window)
    return body


def _new(start):
    return {'start_ms':start,'row_count':0,'non_null_count':0,'sum':0,
            'minimum':None,'maximum':None}


def _close(window,width):
    n = window['non_null_count']
    return dict(window,end_ms_exclusive=window['start_ms']+width,
                null_count=window['row_count']-n,mean=window['sum']/n if n else None)


def stream_window_update(events, window_ms=1000, checkpoint=None, finish=False):
    """Process supplied ordered [sequence, timestamp_ms, integer_or_null] events.

    Nonoverlapping epoch-aligned event-time windows, no empty gap windows.
    Sequence begins at zero and must be contiguous, timestamps nondecreasing.
    Close on the next occupied window or explicit finalization. Resume by
    supplying the returned checkpoint. No I/O, automatic clock, late event
    handling, persistent commit, or exactly-once delivery guarantee.
    """
    width = _integer(window_ms,1,MAX_WINDOW)
    if (not isinstance(events,list) or len(events)>MAX_BATCH or type(finish) is not bool
            or (not events and not finish)):
        raise ValueError('invalid stream batch')
    if checkpoint is None:
        body = {'schema':1,'format':'athena_event_windows','window_ms':width,
                'next_sequence':0,'last_timestamp_ms':None,'closed_events':0,
                'open_window':None,'finished':False}
    else:
        body = _restore(checkpoint,width)
    if body['finished']:
        raise ValueError('stream already finalized')
    if body['next_sequence']+len(events)>MAX_EVENTS:
        raise ValueError('stream event budget exceeded')
    emitted = []
    window = body['open_window']
    seq,last = body['next_sequence'],body['last_timestamp_ms']
    closed = body['closed_events']
    for event in events:
        if not isinstance(event,list) or len(event)!=3:
            raise ValueError('invalid stream event')
        number,timestamp,value = event
        if _integer(number,0,MAX_EVENTS-1)!=seq:
            raise ValueError('noncontiguous event sequence')
        _integer(timestamp,0,MAX_TIMESTAMP)
        if last is not None and timestamp<last:
            raise ValueError('out-of-order event timestamp')
        if value is not None:
            _integer(value,-MAX_VALUE,MAX_VALUE)
        start = timestamp//width*width
        if window is not None and start!=window['start_ms']:
            emitted.append(_close(window,width))
            closed += window['row_count']
            window = None
        if window is None:
            window = _new(start)
        window['row_count'] += 1
        if value is not None:
            window['non_null_count'] += 1
            window['sum'] += value
            window['minimum'] = value if window['minimum'] is None else min(window['minimum'],value)
            window['maximum'] = value if window['maximum'] is None else max(window['maximum'],value)
        seq += 1
        last = timestamp
    if finish and window is not None:
        emitted.append(_close(window,width))
        closed += window['row_count']
        window = None
    body.update(next_sequence=seq,last_timestamp_ms=last,closed_events=closed,
                open_window=window,finished=finish)
    state = _seal(body)
    _restore(state,width)
    return {'method':'ordered_event_time_tumbling_windows','checkpoint':state,
            'previous_checkpoint_sha256':checkpoint['sha256'] if checkpoint is not None else None,
            'accepted_events':len(events),'total_events':seq,'closed_windows':emitted,
            'closed_window_count':len(emitted),'finished':finish,
            'checkpoint_integrity_verified':True,'authenticity_verified':False,
            'persisted':False,'exactly_once_delivery_guaranteed':False}
