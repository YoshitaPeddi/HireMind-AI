"""Download a pinned, checksum-verified Qwen2.5 1.5B GGUF from the official repository."""
import hashlib
from pathlib import Path
import httpx

MODEL=Path(__file__).parent/'models'/'qwen2.5-1.5b-instruct-q4_k_m.gguf'
SHA='6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'
if __name__=='__main__':
    MODEL.parent.mkdir(exist_ok=True)
    temp=MODEL.with_suffix('.part')
    url='https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/'+MODEL.name
    if not MODEL.exists():
        offset=temp.stat().st_size if temp.exists() else 0
        with httpx.stream('GET',url,headers={'Range':f'bytes={offset}-'},follow_redirects=True,timeout=90) as r:
            if r.status_code not in (200,206): raise RuntimeError(f'Model download failed: {r.status_code}')
            with temp.open('ab' if r.status_code==206 else 'wb') as out:
                for chunk in r.iter_bytes(1024*1024):
                    out.write(chunk)
                    if out.tell()%(100*1024**2)==0: print(out.tell()//1024**2,'MiB',flush=True)
    with (MODEL if MODEL.exists() else temp).open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=SHA:
            raise RuntimeError('Incomplete download or checksum mismatch.')
    if not MODEL.exists(): temp.rename(MODEL)
    print('Local model verified')
