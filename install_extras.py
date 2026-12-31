"""Fetch pinned ONNX MiniLM and Whisper artifacts, verifying Hugging Face blob IDs."""
import hashlib
from pathlib import Path
import httpx

ROOT=Path(__file__).parent/'models'
PACKS=[
 ('semantic','sentence-transformers/all-MiniLM-L6-v2','1110a243fdf4706b3f48f1d95db1a4f5529b4d41',['tokenizer.json','onnx/model_qint8_avx512.onnx']),
 ('speech','Systran/faster-whisper-tiny.en','0d3d19a32d3338f10357c0889762bd8d64bbdeba',['config.json','tokenizer.json','vocabulary.txt','model.bin'])
]
def fetch(pack):
    folder,repo,rev,names=pack
    base=ROOT/folder
    base.mkdir(parents=True,exist_ok=True)
    with httpx.Client(timeout=180,follow_redirects=True) as client:
        r=client.get(f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true')
        r.raise_for_status()
        files={x['rfilename']:x for x in r.json()['siblings']}
        for name in names:
            meta=files[name]
            path=base/Path(name).name
            tmp=path.with_suffix('.part')
            def valid(file):
                if not file.exists() or file.stat().st_size!=meta['size']: return False
                if 'lfs' in meta:
                    with file.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()==meta['lfs']['sha256']
                return hashlib.sha1(f"blob {meta['size']}\0".encode()+file.read_bytes()).hexdigest()==meta['blobId']
            if not valid(path):
                with client.stream('GET',f'https://huggingface.co/{repo}/resolve/{rev}/{name}') as stream:
                    if stream.status_code!=200: raise RuntimeError(f'{name}: HTTP {stream.status_code}')
                    with tmp.open('wb') as out:
                        for chunk in stream.iter_bytes(): out.write(chunk)
                if not valid(tmp): raise ValueError('Checksum mismatch: '+name)
                tmp.replace(path)
            print(folder,name,'verified',flush=True)
if __name__=='__main__':
    for pack in PACKS: fetch(pack)
