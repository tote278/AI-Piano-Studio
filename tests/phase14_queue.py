"""Short native two-owner benchmark. One queue, real Basic Pitch CPU."""
import json
import os
import secrets
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from phase14_native import Accounts, Client, Service, sample_wav

if __name__ == "__main__":
    os.umask(0o077)
    password = secrets.token_urlsafe(20)
    with tempfile.TemporaryDirectory(prefix="piano14-queue-") as folder:
        accounts = Accounts(Path(folder))
        accounts.initialize()
        names = ("queue_alpha", "queue_beta")
        for name in names:
            accounts.create(name, name, password)
        accounts.create("operator","Operator",password,"admin")
        service = Service(Path(folder))
        service.env["PIANO_PROFILE"] = "server-auth"
        try:
            service.start()
            users = [Client(service) for _ in names]
            with ThreadPoolExecutor(2) as pool:
                logins = list(pool.map(lambda pair:pair[0].login(pair[1],password), zip(users,names,strict=True)))
            admin = Client(service)
            admin.login("operator",password)
            audio = sample_wav(180)
            sources = [user.upload("Benchmark.wav",audio)["id"] for user in users]
            start = []
            jobs = []
            for user, source in zip(users,sources,strict=True):
                start.append(time.monotonic())
                jobs.append(user.job(source,True)["id"])
            first, end, details = {}, {}, {}
            maximum = {"active": 0, "backendBytes": 0, "workerBytes": 0, "storageBytes": 0}
            while len(end)<2 and time.monotonic()-start[0]<45:
                for index, (user,key) in enumerate(zip(users,jobs,strict=True)):
                    if index in end:
                        continue
                    state = user.state(key)
                    if state["state"] != "queued":
                        first.setdefault(index,time.monotonic())
                    if state["state"] in {"completed","failed","cancelled"}:
                        assert state["state"] == "completed", state
                        end[index] = time.monotonic()
                        details[index] = state["summary"]
                stats = admin.api("admin/summary")
                maximum["active"] = max(maximum["active"], stats["running"])
                maximum["backendBytes"] = max(maximum["backendBytes"], stats["backendBytes"] or 0)
                maximum["workerBytes"] = max(maximum["workerBytes"], *[n or 0 for n in stats["workers"]], 0)
                maximum["storageBytes"] = max(maximum["storageBytes"], stats["storageBytes"])
                time.sleep(.075)
            assert len(end)==2 and maximum["active"]==1
            results = [
                {"queueWaitMs":1000*(first[i]-start[i]),"totalSeconds":end[i]-start[i],
                 "workerCpuSeconds":details[i]["cpuSeconds"],"peakWorkerBytes":details[i]["peakBytes"]}
                for i in range(2)
            ]
        finally:
            service.stop()
    Path(sys.argv[1]).write_text(json.dumps({"concurrentLoginMs":logins,"jobs":results,"peak":maximum},indent=2),"utf-8")
