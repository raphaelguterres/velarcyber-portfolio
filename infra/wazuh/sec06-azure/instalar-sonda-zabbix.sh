#!/usr/bin/env bash
# VELAR SEC-06 - sonda do agente Wazuh no Zabbix da VPS (rodar como root na VPS).
# Segue o padrao dos coletores velar-zabbix-docker e velar-zabbix-backups:
# um timer root le o estado protegido do agente e grava um resumo legivel pelo grupo zabbix;
# o Agent 2 so le esse resumo e descarta resumo com mais de 3 minutos.
# Desfazer: systemctl disable --now velar-zabbix-wazuh.timer;
#           cp -a /etc/zabbix/velar-agent2.conf.before-wazuh-probe /etc/zabbix/velar-agent2.conf;
#           systemctl restart zabbix-agent2
set -euo pipefail

install -d -m 0755 /usr/local/lib/velar-zabbix
cat > /usr/local/lib/velar-zabbix/wazuh-agent-snapshot.sh <<'EOF'
#!/bin/sh
# Resume /var/ossec/var/run/wazuh-agentd.state para o Zabbix. Nao copia chaves nem configuracao.
set -eu
src=/var/ossec/var/run/wazuh-agentd.state
dir=/run/velar-zabbix-wazuh
install -d -m 0750 -o root -g zabbix "$dir"
now=$(date +%s)
status=missing
ack_age=-1
if [ -r "$src" ]; then
  status=$(sed -n "s/^status='\([a-z_]*\)'$/\1/p" "$src")
  ack=$(sed -n "s/^last_ack='\([0-9: -]*\)'$/\1/p" "$src")
  if [ -n "$ack" ]; then ack_age=$(( now - $(date -d "$ack" +%s) )); fi
fi
service=$(systemctl is-active wazuh-agent 2>/dev/null || true)
case "$service" in active|inactive|failed|activating|deactivating) ;; *) service=unknown ;; esac
tmp=$(mktemp "$dir/.snapshot.XXXXXX")
printf '{"status":"%s","last_ack_age":%s,"service":"%s","checked_at":%s}\n' \
  "${status:-unknown}" "$ack_age" "$service" "$now" > "$tmp"
chgrp zabbix "$tmp"
chmod 0640 "$tmp"
mv "$tmp" "$dir/snapshot.json"
EOF
chmod 0755 /usr/local/lib/velar-zabbix/wazuh-agent-snapshot.sh

cat > /etc/systemd/system/velar-zabbix-wazuh.service <<'EOF'
[Unit]
Description=VELAR resumo do agente Wazuh para o Zabbix

[Service]
Type=oneshot
ExecStart=/usr/local/lib/velar-zabbix/wazuh-agent-snapshot.sh
NoNewPrivileges=yes
PrivateTmp=yes
ProtectHome=yes
EOF

cat > /etc/systemd/system/velar-zabbix-wazuh.timer <<'EOF'
[Unit]
Description=VELAR resumo do agente Wazuh a cada minuto

[Timer]
OnBootSec=1min
OnUnitActiveSec=1min
AccuracySec=5s

[Install]
WantedBy=timers.target
EOF

conf=/etc/zabbix/velar-agent2.conf
[ -e "$conf.before-wazuh-probe" ] || cp -a "$conf" "$conf.before-wazuh-probe"
grep -q '^UserParameter=velar.wazuh.snapshot,' "$conf" || \
  echo 'UserParameter=velar.wazuh.snapshot,/usr/bin/find /run/velar-zabbix-wazuh/snapshot.json -type f -mmin -3 -exec /usr/bin/cat {} + | /usr/bin/grep .' >> "$conf"

systemctl daemon-reload
systemctl enable --now velar-zabbix-wazuh.timer
systemctl start velar-zabbix-wazuh.service
systemctl restart zabbix-agent2
sleep 3
cat /run/velar-zabbix-wazuh/snapshot.json
sudo -u zabbix /usr/bin/find /run/velar-zabbix-wazuh/snapshot.json -type f -mmin -3 -exec /usr/bin/cat {} + | grep -q . && echo 'zabbix consegue ler: ok'
systemctl is-active velar-zabbix-wazuh.timer zabbix-agent2
