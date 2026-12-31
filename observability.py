"""Optional self-hosted Langfuse. No credentials or telemetry needed by default."""
import os
from contextlib import nullcontext
from functools import lru_cache

@lru_cache(maxsize=1)
def tracer():
    if not os.getenv('HIREMIND_LANGFUSE_URL'): return None
    from langfuse import Langfuse
    return Langfuse(
        base_url=os.environ['HIREMIND_LANGFUSE_URL'],public_key=os.environ['LANGFUSE_PUBLIC_KEY'],
        secret_key=os.environ['LANGFUSE_SECRET_KEY'])

def span(name):
    client=tracer()
    return client.start_as_current_span(name=name) if client else nullcontext()

