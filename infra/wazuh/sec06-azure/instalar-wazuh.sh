#!/usr/bin/env bash
# VELAR SEC-06 - instala o Wazuh all-in-one (Manager, Indexer e Dashboard) na VM temporaria.
# Roda via "az vm run-command invoke". As credenciais iniciais ficam so na VM, em
# /root/wazuh-install-files.tar, e saem do resultado devolvido ao operador.
set -euo pipefail
cd /root
curl -fsSO https://packages.wazuh.com/4.14/wazuh-install.sh
sha256sum wazuh-install.sh
bash ./wazuh-install.sh -a > /root/wazuh-install.log 2>&1 || { tail -n 30 /root/wazuh-install.log | grep -viE 'password|senha'; exit 1; }
grep -viE 'password|senha|user:' /root/wazuh-install.log | tail -n 15
chmod 600 /root/wazuh-install-files.tar /root/wazuh-install.log
/var/ossec/bin/wazuh-control info | grep -E 'WAZUH_VERSION'
systemctl is-active wazuh-manager wazuh-indexer wazuh-dashboard
ss -ltnp | awk 'NR==1 || /:1514|:1515|:443|:9200|:55000/'
