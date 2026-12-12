#!/bin/sh
# VELAR SEC-03 - fases 4 e 5 do ensaio, no terminal da VM descartavel.
# Uso: sudo /opt/velar-recovery/infra/recovery-drill/ensaio.sh
# Pede o endereco do repositorio e, se houver, a imagem do portal fixada por digest.
# As senhas do B2 e do Restic sao pedidas depois, pelo ensaio.py, sem eco.
set -eu

[ "$(id -u)" -eq 0 ] || { echo "Rode com sudo."; exit 1; }
[ -t 0 ] || { echo "Rode num terminal interativo."; exit 1; }
AQUI=$(dirname "$(readlink -f "$0")")

printf 'Repositorio Restic (s3:https://s3.<regiao>.backblazeb2.com/<bucket>/velar-production): '
read -r REPOSITORIO
printf 'Imagem do portal no GHCR fixada por digest (Enter para usar a tag local): '
read -r PORTAL
if [ -n "$PORTAL" ]; then
  case "$PORTAL" in
    ghcr.io/*@sha256:*) ;;
    *) echo "Use ghcr.io/<dono>/<imagem>@sha256:<digest>."; exit 1 ;;
  esac
  echo "Login no GHCR com um token de leitura de pacotes (read:packages)."
  docker login ghcr.io
  docker pull -q "$PORTAL" >/dev/null
  docker logout ghcr.io >/dev/null
  export VELAR_PORTAL_IMAGE="$PORTAL"
fi

exec python3 "$AQUI/ensaio.py" --repository "$REPOSITORIO" "$@"
