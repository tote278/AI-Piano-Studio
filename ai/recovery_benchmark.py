"""Cold CPU workers, interleaved lengths, same generated PCM for each pair of configs."""
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
import soundfile as sf
from quality_recovery import ORIGINAL,TESTS,read,write
from worker import ROOT,MODEL_PATH

def main():
    audio,sr=sf.read(TESTS/"phase09-final.wav",dtype="float32")
    candidate=read(TESTS/"phase09b-locked.json")["config"]
    results={}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for length in (10,30,60,180,300):
            path=root/(str(length)+".wav")
            sf.write(path,np.resize(audio[:,0],sr*length),sr)
        for idx,settings in enumerate([ORIGINAL,candidate,candidate,candidate]):
            for length in (10,30,60,180,300):
                out=root/f"{idx}-{length}";out.mkdir()
                (out/"settings.json").write_text(json.dumps(settings))
                start=time.perf_counter()
                proc=subprocess.run([sys._base_executable,str(ROOT/"ai/worker.py"),str(root/(str(length)+".wav")),str(MODEL_PATH),str(out)],
                    capture_output=True,timeout=900,env={**os.environ,"__PYVENV_LAUNCHER__":sys.executable,"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"})
                elapsed=time.perf_counter()-start
                if proc.returncode:raise RuntimeError(proc.stdout[-2000:])
                data=read(out/"result.json")
                values={k:data[k] for k in ["modelSeconds","decodeSeconds","inferenceSeconds","postSeconds","workerSeconds","cpuSeconds","peakBytes","count"]}
                values.update(wallSeconds=elapsed,rtf=elapsed/length)
                results.setdefault(str(length),{}).setdefault("original" if idx==0 else "candidate",[]).append(values)
                write("benchmark",results)
    for group in results.values():
        runs=group["candidate"]
        group["summary"]={k:{"median":statistics.median(r[k] for r in runs),"min":min(r[k] for r in runs),"max":max(r[k] for r in runs)} for k in runs[0]}
    write("benchmark",results)
    at=results["180"]["summary"]
    assert at["wallSeconds"]["median"]<=10 and at["peakBytes"]["max"]<=512*1048576

if __name__=="__main__":
    main()
