"""Offline narration, local WAV mixing and subtitle export."""
from pathlib import Path
import wave

from .contract import sha_file
from ...voice import check_model

RATE=48000


def timecode(seconds):
    millis=round(seconds*1000)
    whole,ms=divmod(millis,1000)
    minute,second=divmod(whole,60)
    hour,minute=divmod(minute,60)
    return f"{hour:02d}:{minute:02d}:{second:02d}.{ms:03d}"


def captions(folder,cues,fps):
    vtt=["WEBVTT",""]
    srt=[]
    for n,c in enumerate(cues,1):
        words=c["text"].replace("-->","→")
        start,end=timecode((c["start"]-1)/fps),timecode(c["end"]/fps)
        vtt.extend([f"{start} --> {end}",words,""])
        srt.extend([str(n),f"{start.replace('.',',')} --> {end.replace('.',',')}",words,""])
    for file,content in (("captions.vtt",vtt),("captions.srt",srt),
                         ("transcript.txt",[c["text"] for c in cues])):
        (folder/file).write_text("\n".join(content)+"\n",encoding="utf-8")


def voice_engine(folder):
    import onnxruntime
    from kokoro_onnx import Kokoro

    options=onnxruntime.SessionOptions()
    options.intra_op_num_threads=2
    options.inter_op_num_threads=1
    options.log_severity_level=3
    (model, voice), _ = check_model(folder)
    session=onnxruntime.InferenceSession(str(model),options,providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session,str(voice))


def clip(np,engine,text,length):
    # Use the prior showcase's local Puck voice and trim only low-level tails.
    for speed in (1,1.10,1.20,1.30):
        data,rate=engine.create(text,voice="am_puck",speed=speed,lang="en-us")
        if rate<=0 or not np.isfinite(data).all() or len(data)==0:
            raise ValueError("local speech produced empty or invalid samples")
        step=max(1,rate//100)
        active=np.flatnonzero([np.max(np.abs(data[i:i+step]))>.008 for i in range(0,len(data),step)])
        if not len(active):
            continue
        data=data[max(0,(int(active[0])-3)*step):min(len(data),(int(active[-1])+8)*step)]
        if len(data)/rate<=length:
            return resample(np,data,rate)
    raise ValueError(f"narration exceeds its cue window: {text}")


def resample(np,data,source_rate):
    new=np.arange(round(len(data)*RATE/source_rate))*source_rate/RATE
    old=np.arange(len(data))
    if data.ndim==1:
        return np.interp(new,old,data)
    return np.stack([np.interp(new,old,ch) for ch in data.T],axis=1)


def mix_audio(folder,doc,media,enable_voice,models):
    audio=doc.get("audio",{})
    cues=audio.get("cues",[])
    fps=doc["timeline"]["fps"]
    captions(folder,cues,fps)
    use_voice=enable_voice and audio.get("voice","none")=="puck" and bool(cues)
    if not use_voice and not media:
        return None
    import numpy as np

    mix=np.zeros((round(doc["timeline"]["frames"]*RATE/fps),2))
    if use_voice:
        engine=voice_engine(models)
        for c in cues:
            start=round((c["start"]-1)*RATE/fps)
            available=(c["end"]-c["start"]+1)/fps
            speech=clip(np,engine,c["text"],available-.04)
            peak=max(float(np.max(np.abs(speech))),.01)
            mix[start:start+len(speech)]+=speech[:,None]*(.69/peak)
    for stem in audio.get("stems",[]):
        path=Path(media[stem["file"]]["path"])
        if sha_file(path)!=media[stem["file"]]["sha256"]:
            raise ValueError("production WAV changed after validation")
        with wave.open(str(path),"rb") as w:
            data=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(float).reshape((-1,w.getnchannels()))/32768
            data=resample(np,data,w.getframerate())
        start=round((stem["start"]-1)*RATE/fps)
        data=data[:len(mix)-start]
        mix[start:start+len(data)]+=data*(10**(stem.get("gain_db",-12)/20))
    mix*=min(1,.90/max(.01,float(np.max(np.abs(mix)))))
    output=folder/"mix.wav"
    pending=output.with_suffix(".pending.wav")
    with wave.open(str(pending),"wb") as w:
        w.setparams((2,2,RATE,0,"NONE","not compressed"))
        w.writeframes(np.rint(mix*32767).astype("<i2").tobytes())
    pending.replace(output)
    return output
