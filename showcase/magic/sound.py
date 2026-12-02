"""Compose the original score, Foley and stereo mix for Save Me a Seat."""
import argparse
from hashlib import file_digest
import json
from math import pi
from pathlib import Path
import wave

import numpy as np


RATE = 48_000
DURATION = 48


def note(midi):
    return 440.0 * 2.0 ** ((midi-69)/12)


def timeline(length):
    return np.arange(round(length*RATE),dtype=np.float64)/RATE


def envelope(t, attack, sustain, end):
    rise = np.clip(t/attack,0,1)
    fade = np.clip((end-t)/max(end-sustain,.005),0,1)
    return np.sin(rise*pi/2)**2 * np.sin(fade*pi/2)**2


def mix_at(stem, at, mono, level, pan=0):
    start = round(at*RATE)
    stop = min(start+len(mono),len(stem))
    pan = (pan+1)*pi/4
    signal = mono[:stop-start]*level
    stem[start:stop,0] += np.cos(pan)*signal
    stem[start:stop,1] += np.sin(pan)*signal


def filtered_noise(t, rng, stride):
    # Interpolating noise bands keeps different materials distinct and deterministic.
    x = np.arange(0,len(t)+stride,stride)
    return np.interp(np.arange(len(t)),x,rng.uniform(-1,1,len(x)))


def pulse(length, freq, texture, release):
    t = timeline(length)
    body = np.sin(2*pi*freq*t)
    for partial,level,decay in texture:
        body += level*np.sin(2*pi*freq*partial*t)*np.exp(-t*decay)
    return body*np.exp(-t*release)*envelope(t,.003,length*.72,length)


def strike(stem, rng, at, material, level, pan):
    foley = {
        "glass": (.31,276,((2.46,.7,26),(4.51,.34,70)),14,4),
        "wood": (.34,182,((1.8,.52,37),(3.5,.27,70)),21,3),
        "ratchet": (.18,373,((1.79,.8,31),(4.34,.28,78)),30,5),
        "spring": (.76,239,((2.14,.45,8),(3.7,.36,22)),7,9),
        "stop": (.65,119,((1.61,.48,18),(3.12,.37,48)),15,9),
        "ballast": (.76,61,((2.3,.64,15),(5.1,.38,31)),7,15),
        "feather": (.51,124,((1.6,.06,5),),10,14),
    }
    length,freq,partials,fade,grain = foley[material]
    t = timeline(length)
    sound = pulse(length,freq,partials,fade)*.57+filtered_noise(t,rng,grain)*np.exp(-t*fade*.9)*.43
    mix_at(stem,at,sound*envelope(t,.004,length*.61,length),level,pan)


def ambient(stem, rng):
    t = timeline(DURATION)
    wind = filtered_noise(t,rng,39)*.533 + filtered_noise(t,rng,7)*.21
    pressure = filtered_noise(t,rng,2100)
    loudness = np.interp(t,[0,2.4,4,5.2,9.2,10.2,14.5,16,20,21,24,30.2,36.2,37.2,44,47,48],
                           [.60,.67,.21,.17,.16,.76,.72,.22,.17,.13,.64,.48,.08,.045,.034,.028,0])
    sky = (wind*(.68+.32*np.sin(t*1.46+.25))+pressure*.33)*loudness
    mix_at(stem,0,sky,.24,-.45)
    mix_at(stem,0,sky*.60+filtered_noise(t,rng,23)*loudness*.50,.19,.64)
    for at in (.34,2.43,3.14,8.4,10.14,11.11,11.96,13.55,14.96,24.23,25.77,28.15,31.44,33.02,35.90):
        strike(stem,rng,at,"feather",.035,rng.uniform(-.8,.8))


def effects(stem, rng, temporary):
    cues = [
        (.78,"glass",.62,-.31),(1.29,"feather",.36,.53),
        (5.05,"wood",.27,.26),(7.02,"wood",.25,.26),
        (11.43,"stop",.29,.44),(13.03,"stop",.34,.43),
        (17.10,"wood",.13,.31),(18.30,"spring",.31,.22),
        (22.25,"spring",.41,.08),(22.81,"ratchet",.29,.11),(23.15,"ratchet",.26,.22),
        (23.49,"stop",.32,.27),(25.51,"ballast",.38,.34),(28.10,"ratchet",.22,.42),
        (32.98,"feather",.28,-.22),(33.70,"wood",.15,.30),(35.78,"feather",.22,.51),
        (38.24,"feather",.21,.26),(40.43,"wood",.29,.17),(41.43,"wood",.26,.23),
    ]
    if not temporary:
        for at,level in [(11.2,.14),(12.94,.16),(26.14,.2),(26.34,.23),(26.61,.23),(26.89,.25),(27.21,.21),
                         (27.55,.18),(27.88,.15)]:
            cues.append((at,"ratchet",level,.4))
    for at,material,level,pan in sorted(cues):
        strike(stem,rng,at,material,level,pan)
    if not temporary:
        t = timeline(3.5)
        lift = np.sin(2*pi*(47*t+3.8*t*t))*.54+filtered_noise(t,rng,16)*.46
        mix_at(stem,25.3,lift*envelope(t,.26,1.84,3.5),.105,.31)


def score(stem, temporary):
    # Original motif built from hesitation, an answering third and a breath.
    melody = [(5.03,53,.18),(7.03,57,.12),(8.05,55,.093),(12.1,41,.085),(14.26,45,.069),
              (17.79,50,.076),(22.38,50,.105),(23.17,57,.095),(25.82,55,.106),(27.22,62,.1),
              (29.32,57,.11),(32.12,58,.083),(33.6,62,.09),(35.38,60,.075),
              (38.18,65,.057),(40.43,65,.120),(41.43,69,.114),(43.1,62,.082),
              (44.91,65,.096),(45.15,69,.073),(45.43,74,.078)]
    for i,(at,midi,level) in enumerate(melody):
        length = min(DURATION-at,2.35)
        mallet = pulse(length,note(midi),((2.02,.48,5.5),(3.6,.13,12),(5.17,.07,15)),2.2)
        mix_at(stem,at,mallet,level,-.26 if i%2 else .23)
        if at+.13<DURATION and not temporary:
            mix_at(stem,at+.13,mallet,level*.18,.53 if i%2 else -.49)
    if not temporary:
        chords = [(4.36,3.5,(41,48,55),.027),(10.4,4.1,(38,45,53),.035),
                  (24.3,6.2,(43,50,57),.079),(31.0,5.1,(46,53,62),.068),
                  (37.12,6.7,(41,53,60,69),.092),(44.0,3.97,(41,53,65,69),.087)]
        for at,length,pitches,level in chords:
            t = timeline(length)
            for i,midi in enumerate(pitches):
                f = note(midi)
                body = np.sin(2*pi*f*t+0.31*np.sin(2*pi*.42*t))
                body += .22*np.sin(2*pi*(f*2+.39)*t)
                mix_at(stem,at,body*envelope(t,.9,length*.54,length),
                       level/len(pitches)**.50,(-.55+.34*i))


def write_audio(file, signal):
    pcm = np.clip(np.round(signal*32767),-32768,32767).astype("<i2")
    with wave.open(str(file),"wb") as output:
        output.setparams((2,2,RATE,0,"NONE","not compressed"))
        output.writeframes(pcm.tobytes())
    with file.open("rb") as source:
        sha = file_digest(source,"sha256").hexdigest()
    return {"samples":len(pcm), "sample_rate":RATE, "channels":2, "sha256":sha,
            "peak_dbfs":round(float(20*np.log10(np.abs(signal).max())),2)}


def render(output, temporary=False):
    output.mkdir(parents=True)
    rng = np.random.default_rng(120221)
    stems = {name:np.zeros((RATE*DURATION,2),dtype=np.float64) for name in ("ambience","effects","score")}
    ambient(stems["ambience"],rng)
    effects(stems["effects"],rng,temporary)
    score(stems["score"],temporary)
    final = sum(stems.values())
    # Preserve stem balance. A common scalar keeps the summed assets identical to the mix before PCM quantization.
    gain = min(4,.81/np.abs(final).max())
    t = timeline(DURATION)
    end = np.clip((DURATION-t)/.46,0,1)**2
    manifest = {name:write_audio(output/f"{name}.wav",signal*gain*end[:,None])
                for name,signal in {**stems,"mix":final}.items()}
    (output/"sound-receipt.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    cli.add_argument("--temporary",action="store_true")
    args = cli.parse_args()
    render(args.output,args.temporary)


if __name__ == "__main__":
    main()
