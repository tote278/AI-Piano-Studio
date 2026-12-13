#!/usr/bin/env bash
# Run as the ordinary Ubuntu user in a visible terminal. sudo prompts there.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
. /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_CODENAME" == noble && "$(dpkg --print-architecture)" == amd64 ]]
[[ "$(ps -p 1 -o comm=)" == systemd ]]
[[ -t 0 && -t 1 ]] || { echo 'Use a terminal for interactive sudo.' >&2; exit 1; }
packages=(docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin)
for old in docker.io docker-compose docker-compose-v2 docker-doc podman-docker containerd runc; do
    if [[ "$(dpkg-query -W -f='${db:Status-Status}' "$old" 2>/dev/null || true)" == installed ]]; then
        echo "Existing package requires a separate review: $old" >&2
        exit 1
    fi
done
echo 'Installing Docker CE, CLI, containerd, Buildx and Compose via the official APT repository.'
echo 'Authenticate with your Ubuntu password directly in this terminal.'
if ! sudo -v; then
    echo 'sudo authentication was not completed.' >&2
    exit 1
fi
exec > >(tee -a "$root/tests/phase15c1-engine-install.log") 2>&1
scratch=$(mktemp -d /tmp/piano-docker-apt.XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT
curl --fail --silent --show-error --location --proto '=https' \
    https://download.docker.com/linux/ubuntu/gpg -o "$scratch/docker.asc"
mkdir -m 700 -- "$scratch/gnupg"
fingerprint=$(gpg --homedir "$scratch/gnupg" --batch --show-keys --with-colons "$scratch/docker.asc" |
    awk -F: '$1 == "fpr" && !found { print $10; found=1 }')
[[ "$fingerprint" == 9DC858229FC7DD38854AE2D88D81803C0EBFCD88 ]]
cat > "$scratch/docker.sources" <<'EOF'
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
for path in /etc/apt/keyrings/docker.asc /etc/apt/sources.list.d/docker.sources; do
    if [[ -e "$path" ]] && ! cmp -s "$path" "$scratch/${path##*/}"; then
        echo "Existing APT configuration differs: $path" >&2
        exit 1
    fi
done
if [[ ! -d /etc/apt/keyrings ]]; then sudo install -d -m 0755 /etc/apt/keyrings; fi
sudo install -m 0644 "$scratch/docker.asc" /etc/apt/keyrings/docker.asc
sudo install -m 0644 "$scratch/docker.sources" /etc/apt/sources.list.d/docker.sources
sudo apt-get update
candidate=$(LC_ALL=C apt-cache policy docker-ce | awk '$1 == "Candidate:" {print $2}')
[[ "$candidate" == *~ubuntu.24.04~noble ]]
dpkg --compare-versions "$candidate" ge '5:29.9.3-1~ubuntu.24.04~noble'
versions=("docker-ce=$candidate" "docker-ce-cli=$candidate" "${packages[@]:2}")
sudo apt-get -s install --no-remove "${versions[@]}"
sudo apt-get install -y --no-remove "${versions[@]}"
sudo systemctl start docker containerd
sudo systemctl --no-pager status docker containerd
dpkg-query -W "${packages[@]}"
sudo docker --context default version
sudo docker --context default info
sudo docker --context default compose version
sudo docker --context default context ls
stat -c '%a %U:%G %n' /var/run/docker.sock
sudo docker --context default run --rm --platform linux/amd64 \
    hello-world@sha256:d1a8d0a4eeb63aff09f5f34d4d80505e0ba81905f36158cc3970d8e07179e59e
printf '%s\n' 'ENGINE_OK' | tee "$root/tests/phase15c1-engine-ready.txt"
