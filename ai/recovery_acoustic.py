"""Read bounded excerpts for reporting after the candidate lock. Keep source media temporary."""
import base64
import csv
import hashlib
import io
import json
import os
import subprocess
import tempfile
import urllib.request
import wave
import zipfile
from pathlib import Path

import numpy as np
from acoustic_check import BASE, RemoteZip
from quality_recovery import Clip, ORIGINAL, TESTS, read, write
from worker import MODEL_PATH, ROOT, decode, load_model


def main():
    config=read(TESTS/"phase09b-locked.json")["config"]
    session=load_model(MODEL_PATH)
    with urllib.request.urlopen(BASE+".csv",timeout=25) as resp:
        entries=[r for r in csv.DictReader(io.StringIO(resp.read(1600000).decode())) if r["split"]=="test"][:3]
    metrics={}
    def compare(clip):
        return {label:clip.score(c,True) for label,c in [("original",ORIGINAL),("pianoClean",config)]}
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td);runner=folder/"parse.cjs"
        js="import {parseMidi} from './frontend/src/midi/parser';let s=parseMidi(Uint8Array.from(Buffer.from(require('fs').readFileSync(0,'utf8'),'base64')));console.log(JSON.stringify(s.notes.filter(n=>n.start<15).map(n=>[n.start,Math.min(n.keyEnd,15),n.pitch,n.velocity,n.end>n.keyEnd?'pedal':'key',Math.min(n.end,15)])))"
        subprocess.run(["node","--input-type=module","-e","import {buildSync} from 'esbuild';buildSync({stdin:{contents:"+json.dumps(js)+",resolveDir:process.cwd()},bundle:true,platform:'node',outfile:"+json.dumps(str(runner))+"})"],cwd=ROOT,check=True)
        for entry in entries:
            remote=RemoteZip()
            with zipfile.ZipFile(remote) as archive:
                midi=archive.read("maestro-v3.0.0/"+entry["midi_filename"])
                with archive.open("maestro-v3.0.0/"+entry["audio_filename"]) as packed,wave.open(packed) as src:
                    pcm=src.readframes(15*src.getframerate());path=folder/"excerpt.wav"
                    with wave.open(str(path),"wb") as out:out.setparams(src.getparams());out.writeframes(pcm)
            truth=json.loads(subprocess.check_output(["node",str(runner)],input=base64.b64encode(midi)))
            metrics[entry["audio_filename"]]={"metadata":entry,"seconds":[0,15],"license":"CC BY-NC-SA 4.0","bytes":remote.bytes,
                "midiSha256":hashlib.sha256(midi).hexdigest(),"pcmSha256":hashlib.sha256(pcm).hexdigest(),
                "scores":compare(Clip(session,entry["canonical_title"],truth,path))}
            write("acoustic",metrics)
    piano=decode(TESTS/"phase09-final.wav")[0];truth=read(TESTS/"phase09-final.json")["events"]
    axis=np.arange(len(piano))/22050
    variants={"tone":piano+.035*np.sin(2*np.pi*196*axis)*(np.sin(axis*4)**2)}
    vocal_path=Path(os.getenv("TEMP","."))/"basic-pitch-phase09-ref/tests/resources/vocadito_10.wav"
    if vocal_path.is_file() and hashlib.sha256(vocal_path.read_bytes()).hexdigest()=="0978bde1c130ae26a9cfcd90012f12fdaf9877bbe45cf21c5237ba7ac9b8703b":
        vocal=np.resize(decode(vocal_path)[0],len(piano))
        variants["pianoPlusVoice"]=piano+vocal*np.sqrt(np.mean(piano**2)/np.mean(vocal**2))
    write("mixed",{k:compare(Clip(session,k,truth,mono=v.astype(np.float32))) for k,v in variants.items()})

if __name__=="__main__":
    main()
