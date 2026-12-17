#!/usr/bin/env bash
# Run from the repository root. The Oracle host key must already be verified.
set -euo pipefail
: "${API_IP:?Set API_IP to the Oracle instance public IPv4 address}"
python3 -c 'import ipaddress,sys; assert ipaddress.IPv4Address(sys.argv[1]).is_global' "$API_IP"
host="ubuntu@$API_IP"
release=$(date -u +%Y%m%d%H%M%S)
remote="meditation/$release"
ssh_options=(-o StrictHostKeyChecking=yes -o BatchMode=yes)
ssh "${ssh_options[@]}" "$host" "cloud-init status --wait && sudo docker compose version && mkdir -p $remote"
docker build --platform linux/arm64 -t "meditation-api:$release" .
docker save "meditation-api:$release" | gzip | ssh "${ssh_options[@]}" "$host" 'gunzip | sudo docker load'
scp "${ssh_options[@]}" deploy/compose.yaml deploy/Caddyfile "$host:$remote/"

# Transfer only the three secrets required by the API. No .env, command-line
# secrets, or registry. The parent directory is accessible only to root.
poetry run python - <<'PY' | ssh "${ssh_options[@]}" "$host" 'sudo tar --extract --file=- --directory=/etc/meditation --numeric-owner --same-permissions'
import io
import tarfile
import sys
from config.settings import get_settings

s = get_settings()
values = {
    "DB_URL": s.database.url,
    "VOYAGE_API_KEY": s.embedding.voyage_api_key,
    "GROQ_API_KEY": s.llm.groq_api_key.get_secret_value() if s.llm.groq_api_key else None,
}
if not all(values.values()) or "sslmode=require" not in s.database.url:
    raise SystemExit("Expected TLS-enabled DB_URL, VOYAGE_API_KEY and GROQ_API_KEY")
with tarfile.open(mode="w|", fileobj=sys.stdout.buffer) as archive:
    for name, value in values.items():
        data = value.encode()
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.uid, info.gid = len(data), 0o400, 10001, 10001
        archive.addfile(info, io.BytesIO(data))
PY
ssh "${ssh_options[@]}" "$host" "cd $remote && printf 'RELEASE=%s\\nAPI_IP=%s\\n' '$release' '$API_IP' > .env && sudo docker compose up -d --wait --wait-timeout 120"
echo "Oracle release $release"
curl --fail --silent --show-error --retry 10 --retry-delay 6 --retry-all-errors --max-time 8 "https://$API_IP/healthz"
