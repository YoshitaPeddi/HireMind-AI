"""Local Whisper transcription. Only short uncompressed WAV input is accepted."""
import wave,io,threading
from pathlib import Path
from importlib.util import find_spec
from functools import lru_cache
ROOT=Path(__file__).parent/'models'/'speech'
lock=threading.Lock()

def speech_ready():
    return bool(all((ROOT/n).exists() for n in ('model.bin','tokenizer.json','config.json','vocabulary.txt')) and find_spec('faster_whisper'))

@lru_cache(maxsize=1)
def model():
    from faster_whisper import WhisperModel
    return WhisperModel(str(ROOT),device='cpu',compute_type='int8',cpu_threads=3,local_files_only=True)

def transcribe(raw):
    import numpy as np
    try:
        with wave.open(io.BytesIO(raw),'rb') as wav:
            if (wav.getnchannels(),wav.getframerate(),wav.getsampwidth())!=(1,16000,2) or not 1600<=wav.getnframes()<=960000:
                raise ValueError
            samples=np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2').astype('float32')/32768
    except (EOFError,wave.Error): raise ValueError
    if not samples.size or abs(samples).max()<.005: return ''
    with lock:
        segments,_=model().transcribe(samples,language='en',beam_size=1,condition_on_previous_text=False)
        return ' '.join(seg.text.strip() for seg in segments)[:4000]

