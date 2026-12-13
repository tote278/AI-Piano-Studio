"""Read scoped Docker metadata without persisting container environment details."""
import json
import subprocess
from pathlib import Path

ENGINE = ("sudo", "docker", "--context", "default")
STUDIO = "piano-homelab-app-studio-1"
PORTAINER = "piano-homelab-management-portainer-1"
ROOT = Path(__file__).resolve().parents[1]


def docker(*args):
    return subprocess.check_output([*ENGINE, *args], timeout=30)


def main():
    inspect_keys = (
        "{{json .Name}}", "{{json .Config.Image}}", "{{json .State.Status}}",
        '{{json (index .Config.Labels "com.docker.compose.project")}}',
        "{{json .Mounts}}", "{{json .NetworkSettings.Ports}}",
    )
    ids = docker("ps", "-aq").decode().splitlines()
    rows = []
    for line in docker("inspect","--format","\t".join(inspect_keys),*ids).decode().splitlines() if ids else []:
        name, image, state, project, mounts, ports = map(json.loads, line.split("\t"))
        role = "running service" if project in {"piano-homelab-app","piano-homelab-management"} else (
            "isolated QA" if (project or "").startswith(("piano-homelab-qa-","piano-homelab-restore-"))
            else "other / unchanged"
        )
        rows.append({"name":name.lstrip("/"),"image":image,"state":state,"project":project,"purpose":role,
                     "mounts":[{"type":m["Type"],"target":m["Destination"],"volume":m.get("Name")} for m in mounts],
                     "published":{port:target for port,target in (ports or {}).items() if target}})
    stats = docker("stats","--no-stream","--format","{{json .}}",STUDIO,PORTAINER).decode().splitlines()
    logs = subprocess.run([*ENGINE,"logs","--tail","20",STUDIO],capture_output=True,timeout=15,check=True)
    result = {"docker":docker("version","--format","{{.Server.Version}}").decode().strip(),
              "compose":docker("compose","version","--short").decode().strip(),
              "total":len(rows),"running":sum(r["state"]=="running" for r in rows),
              "containers":sorted(rows,key=lambda r:r["name"]),
              "networks":docker("network","ls","--filter","name=piano-homelab","--format","{{.Name}}").decode().splitlines(),
              "volumes":docker("volume","ls","--filter","name=piano-homelab","--format","{{.Name}}").decode().splitlines(),
              "stats":[json.loads(line) for line in stats],
              "studioLogReadable":True,"studioLogsLineCount":len((logs.stdout+logs.stderr).splitlines())}
    (ROOT/"tests/phase15c2-docker-host.json").write_text(json.dumps(result,indent=2),"utf-8")


if __name__ == "__main__":
    main()
