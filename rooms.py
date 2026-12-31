"""Optional single-use LiveKit rooms for short offline dictation turns."""
import asyncio, os, uuid, io, wave, time, logging
from datetime import timedelta
from speech import transcribe,speech_ready
from importlib.util import find_spec

active=set()

def enabled():
    return bool(speech_ready() and os.getenv('LIVEKIT_URL') and os.getenv('LIVEKIT_API_KEY')
        and os.getenv('LIVEKIT_API_SECRET') and find_spec('livekit'))

def ticket(room,identity):
    from livekit import api
    return (api.AccessToken(os.environ['LIVEKIT_API_KEY'],os.environ['LIVEKIT_API_SECRET'])
            .with_identity(identity).with_ttl(timedelta(minutes=2))
            .with_grants(api.VideoGrants(room_join=True,room=room,can_publish=identity=='speaker',
                                        can_subscribe=identity=='listener',can_publish_data=identity=='listener'))
            .to_jwt())

async def listen(room,track):
    import numpy as np
    from livekit import rtc
    frames=bytearray()
    last=None
    start=time.monotonic()
    stream=rtc.AudioStream(track,sample_rate=16000,num_channels=1)
    try:
        async for event in stream:
            pcm=bytes(event.frame.data)
            frames.extend(pcm)
            if np.abs(np.frombuffer(pcm,dtype='<i2').astype('int32')).max()>650:
                last=time.monotonic()
            if len(frames)>=1856000 or (last and time.monotonic()-last>1.6) or (not last and time.monotonic()-start>12): break
        buf=io.BytesIO()
        with wave.open(buf,'wb') as out:
            out.setparams((1,2,16000,0,'NONE','NONE'))
            out.writeframes(frames)
        text=await asyncio.to_thread(transcribe,buf.getvalue()) if last else ''
        await room.local_participant.publish_data(text.encode() or b' ',reliable=True,topic='transcript')
        await asyncio.sleep(.6)
    finally: await stream.aclose()

async def create():
    from livekit import rtc
    if len(active)>=4: raise RuntimeError('Busy')
    name='voice-'+uuid.uuid4().hex
    room=rtc.Room()
    incoming=asyncio.get_running_loop().create_future()
    @room.on('track_subscribed')
    def subscribed(track,publication,participant):
        if not incoming.done() and track.kind==rtc.TrackKind.KIND_AUDIO: incoming.set_result(track)
    await asyncio.wait_for(room.connect(os.environ['LIVEKIT_URL'],ticket(name,'listener')),12)
    async def run():
        try:
            track=await asyncio.wait_for(incoming,25)
            await asyncio.wait_for(listen(room,track),90)
        except Exception: logging.warning('Voice room closed before transcription')
        finally: await room.disconnect()
    task=asyncio.create_task(run())
    active.add(task)
    task.add_done_callback(active.discard)
    return dict(url=os.getenv('LIVEKIT_BROWSER_URL',os.environ['LIVEKIT_URL']),token=ticket(name,'speaker'))

