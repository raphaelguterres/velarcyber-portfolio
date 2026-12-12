#!/usr/bin/env python3
"""VELAR SEC-06 - cria no Zabbix da VPS o item, a regra e a acao ntfy da sonda do agente Wazuh.

Rodar como root na VPS, depois de instalar-sonda-zabbix.sh. Usa a API local do painel
(127.0.0.1:18080). A senha do painel e lida do arquivo privado ou pedida sem eco;
ela nao aparece na tela nem fica salva. Pode ser rodado de novo: o que ja existe e mantido.
A acao nova copia os destinatarios e a mensagem da acao "VELAR public HTTPS via ntfy".
"""
import getpass
import glob
import json
import sys
import urllib.request

API = "http://127.0.0.1:18080/api_jsonrpc.php"
HOST = "VELAR VPS"
ACAO_MODELO = "VELAR public HTTPS via ntfy"
ACAO_NOVA = "VELAR agente Wazuh via ntfy"
TRIGGER = "Agente Wazuh da VPS sem conexao com a central"
token = None


def api(metodo, params):
    corpo = json.dumps({"jsonrpc": "2.0", "method": metodo, "params": params, "id": 1}).encode()
    cab = {"Content-Type": "application/json-rpc"}
    if token:
        cab["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(API, corpo, cab), timeout=15) as r:
        resp = json.load(r)
    if "error" in resp:
        sys.exit(f"Erro da API em {metodo}: {resp['error'].get('data') or resp['error'].get('message')}")
    return resp["result"]


def limpar(obj):
    """Remove ids gerados pelo Zabbix para reaproveitar operacoes em outra acao."""
    if isinstance(obj, dict):
        return {k: limpar(v) for k, v in obj.items() if k not in ("operationid", "actionid", "opmessageid")}
    if isinstance(obj, list):
        return [limpar(v) for v in obj]
    return obj


usuario = input("Usuario do painel Zabbix: ").strip()
arquivos = glob.glob("/root/.local/share/velar-zabbix-pilot/.panel-password") + \
    glob.glob("/home/*/.local/share/velar-zabbix-pilot/.panel-password")
if arquivos:
    with open(arquivos[0]) as f:
        senha = f.read().strip()
    print(f"Senha lida de {arquivos[0]}")
else:
    senha = getpass.getpass("Senha do painel (nao aparece): ")
token = api("user.login", {"username": usuario, "password": senha})
del senha

hosts = api("host.get", {"filter": {"host": [HOST]}, "output": ["hostid"]})
if not hosts:
    sys.exit(f"Host {HOST} nao encontrado.")
hostid = hosts[0]["hostid"]


def item(chave, **campos):
    achado = api("item.get", {"hostids": hostid, "filter": {"key_": chave}, "output": ["itemid"]})
    if achado:
        print(f"item {chave}: ja existe")
        return achado[0]["itemid"]
    base = {"hostid": hostid, "key_": chave, "tags": [{"tag": "component", "value": "wazuh"}]}
    base.update(campos)
    novo = api("item.create", base)["itemids"][0]
    print(f"item {chave}: criado")
    return novo


mestre = item("velar.wazuh.snapshot", name="Wazuh agente: resumo", type=7, value_type=4,
              delay="1m", history="7d", trends="0")


def dependente(chave, nome, tipo_valor, caminho):
    return item(chave, name=nome, type=18, master_itemid=mestre, value_type=tipo_valor, history="30d",
                preprocessing=[{"type": 12, "params": caminho,
                                "error_handler": 0, "error_handler_params": ""}])


dependente("velar.wazuh.status", "Wazuh agente: estado da conexao", 1, "$.status")
dependente("velar.wazuh.service", "Wazuh agente: servico", 1, "$.service")
dependente("velar.wazuh.last_ack_age", "Wazuh agente: segundos desde a ultima confirmacao", 0, "$.last_ack_age")

# A conexao so conta como perdida sem nenhuma leitura "connected" em 3 min: o caminho do NetBird
# oscilou por 20 a 40 s tres vezes em 12/12/2026 e cada queda curta virava um alerta.
expr = (f'last(/{HOST}/velar.wazuh.service)<>"active"'
        f' or count(/{HOST}/velar.wazuh.status,3m,"eq","connected")=0'
        f' or last(/{HOST}/velar.wazuh.last_ack_age)>180'
        f' or nodata(/{HOST}/velar.wazuh.snapshot,5m)=1')
achado = api("trigger.get", {"hostids": hostid, "filter": {"description": TRIGGER}, "output": ["triggerid"]})
if achado:
    triggerid = achado[0]["triggerid"]
    print("regra: ja existe")
else:
    triggerid = api("trigger.create", {
        "description": TRIGGER, "expression": expr, "priority": 4, "manual_close": 0,
        "comments": "SEC-06. Servico parado (imediato), nenhuma leitura connected nos ultimos 3 min "
                    "(tolera quedas curtas do NetBird), confirmacao da central com mais de 3 min "
                    "ou resumo ausente por 5 min.",
        "tags": [{"tag": "component", "value": "wazuh"}]})["triggerids"][0]
    print("regra: criada")

if api("action.get", {"filter": {"name": ACAO_NOVA}, "output": ["actionid"]}):
    print("acao ntfy: ja existe")
else:
    modelo = api("action.get", {"filter": {"name": ACAO_MODELO}, "output": "extend",
                                "selectOperations": "extend", "selectRecoveryOperations": "extend"})
    if not modelo:
        sys.exit(f"Acao modelo {ACAO_MODELO} nao encontrada.")
    m = modelo[0]
    api("action.create", {
        "name": ACAO_NOVA, "eventsource": 0, "status": 0, "esc_period": m["esc_period"],
        "filter": {"evaltype": 0, "conditions": [{"conditiontype": 2, "operator": 0, "value": triggerid}]},
        "operations": limpar(m["operations"]),
        # Operacoes de recuperacao nao aceitam os campos de escalonamento das operacoes normais.
        "recovery_operations": [{k: v for k, v in o.items() if k not in (
            "evaltype", "esc_period", "esc_step_from", "esc_step_to", "opconditions")}
            for o in limpar(m["recovery_operations"])]})
    print("acao ntfy: criada (copiou destinatarios e mensagem da acao HTTPS)")

api("user.logout", [])
print("Pronto. Confira em Monitoring > Latest data, filtro VELAR VPS, tag component=wazuh.")
