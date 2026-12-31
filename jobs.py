"""Persistent per-interview graph checkpoints and optional private Celery queue."""
import os, sqlite3, zlib, base64
from contextlib import closing
from langgraph.checkpoint.sqlite import SqliteSaver
from workflow import graph
from observability import span

def evaluate(session,answer,checkpoint=None):
    step=session['step']
    config={'configurable':{'thread_id':session['id']}}
    with closing(sqlite3.connect(':memory:',check_same_thread=False)) as conn, span('interview.turn'):
        if checkpoint:
            conn.deserialize(zlib.decompress(base64.b64decode(checkpoint)))
        pipeline=graph.compile(checkpointer=SqliteSaver(conn))
        if checkpoint:
            previous=pipeline.get_state(config).values
            if previous['session']['step']!=step: raise ValueError('Checkpoint out of sync')
            # Restore topic-level history, but never reuse tool arguments or answer text.
            session['memory'].update(previous['session'].get('memory',{}))
        turn=pipeline.invoke(dict(session=session,answer=answer,events=[],retry=0,evidence='',
                             sources=[],decision='',semantic_match=0.),config)
        s=turn['session']
        s['items'][step]['trace']=turn['events']
        state=None
        if s['score'] is None:
            state=base64.b64encode(zlib.compress(conn.serialize())).decode()
        return s,state

queue=None
if os.getenv('HIREMIND_REDIS'):
    from celery import Celery
    url=os.environ['HIREMIND_REDIS']
    queue=Celery('hiremind',broker=url,backend=url)
    queue.conf.update(result_expires=300,accept_content=['json'],task_serializer='json',
                      result_serializer='json',worker_prefetch_multiplier=1,task_time_limit=300)
    task=queue.task(name='hiremind.review')(evaluate)

def dispatch(s,a,checkpoint):
    if queue:
        job=task.delay(s,a,checkpoint)
        try: return job.get(timeout=300)
        finally: job.forget()
    return evaluate(s,a,checkpoint)

