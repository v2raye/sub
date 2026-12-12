#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p bin
if ! sha256sum --check --status bin/requirements.sha256 2>/dev/null; then
  python -m pip install -r requirements.txt
  sha256sum requirements.txt > bin/requirements.sha256
fi
fetch() {
  if [[ -f "$2" ]] && echo "$3  $2" | sha256sum -c --status -; then
    return 0
  fi
  curl -fsSL --retry 4 --max-time 150 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
fetch https://github.com/MetaCubeX/mihomo/releases/download/v1.19.34/mihomo-linux-amd64-compatible-v1.19.34.gz bin/mihomo.gz 2763f5b414527f7baf6dc57e3f82f3ab561eedf34bfd7c2f2cde1f7e592efe06
fetch https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/9c863de0decbc42a03b2e75fcb69b7cedb24487b/GeoLite2-ASN.mmdb bin/ASN.mmdb e8cede591d160c88646a255db7f25da9088bbc9fcf8a3301425e375da07f462b
gzip -dc bin/mihomo.gz > bin/mihomo
chmod +x bin/mihomo
python -m unittest discover -s scripts
python scripts/build_mrs.py
