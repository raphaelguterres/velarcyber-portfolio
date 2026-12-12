#!/bin/sh
# VELAR SEC-03 - fase 2 do ensaio: ferramentas na VM descartavel.
# Roda como root por "az vm run-command", chamado por criar-vm-ensaio.ps1.
# Recebe VELAR_COMMIT: o commit do velarcyber-portfolio com os scripts de recuperacao.
# Nao recebe nem grava credencial nenhuma.
set -eu

case "${VELAR_COMMIT:-}" in
  *[!0-9a-f]* | "") echo "PREPARO_FALHOU: VELAR_COMMIT invalido"; exit 1 ;;
esac
[ "${#VELAR_COMMIT}" -eq 40 ] || { echo "PREPARO_FALHOU: VELAR_COMMIT precisa ter 40 caracteres"; exit 1; }
case "$(hostname)" in
  vm-velar-recovery*) ;;
  *) echo "PREPARO_FALHOU: este script so roda na VM do ensaio"; exit 1 ;;
esac

export DEBIAN_FRONTEND=noninteractive
apt-get update -q >/tmp/velar-apt.log 2>&1
apt-get install -y -q docker.io restic python3 git ca-certificates >>/tmp/velar-apt.log 2>&1
systemctl enable --now docker >/dev/null 2>&1

# O repositorio de producao usa o Restic 0.16.4, o mesmo do Ubuntu 24.04.
restic version | grep -q 'restic 0\.16\.4 ' || { echo "PREPARO_FALHOU: Restic diferente de 0.16.4"; exit 1; }

# Marca que o validador exige para aceitar rodar fora do PC (scripts/recovery).
echo velar-recovery-azure > /etc/velar-recovery-lab
chmod 0644 /etc/velar-recovery-lab

# Scripts publicos, fixados por commit.
rm -rf /opt/velar-recovery
git clone -q https://github.com/raphaelguterres/velarcyber-portfolio.git /opt/velar-recovery
git -C /opt/velar-recovery -c advice.detachedHead=false checkout -q "$VELAR_COMMIT"
[ "$(git -C /opt/velar-recovery rev-parse HEAD)" = "$VELAR_COMMIT" ] || { echo "PREPARO_FALHOU: commit nao conferiu"; exit 1; }

# Imagens: as do site vem fixadas por digest no proprio validador.
for imagem in $(grep -oE 'docker\.io/library/[a-z]+@sha256:[0-9a-f]{64}' \
    /opt/velar-recovery/scripts/recovery/validate_site_restore.py); do
  docker pull -q "$imagem" >/dev/null
done
docker pull -q postgres:17 >/dev/null

echo "PREPARO_OK commit=$VELAR_COMMIT restic=$(restic version | cut -d' ' -f2) docker=$(docker version --format '{{.Server.Version}}') imagens=$(docker image ls -q | wc -l)"
