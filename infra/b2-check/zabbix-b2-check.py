#!/usr/bin/env python3
"""VELAR - cria no Zabbix da VPS os itens, a regra e a acao ntfy do restic check semanal do B2.

Rodar na VPS, depois de instalar velar-b2-check e a nova backup-snapshot.py. Le a senha do
painel do arquivo privado. Pode rodar de novo: o que ja existe e mantido.
Itens dependentes de velar.backup.snapshot, no mesmo formato dos itens local e b2:
  velar.backup.b2_check.status | .last_success | .age_seconds
Regra: status diferente de ok (failed, stale depois de 8 dias, unknown) ou resumo ausente.
A acao copia os destinatarios e a mensagem de "VELAR Zabbix backup via ntfy".
"""
import glob
import json
import sys
import urllib.request

API = "http://127.0.0.1:18080/api_jsonrpc.php"
HOST = "VELAR VPS"
MESTRE = "velar.backup.snapshot"
ACAO_MODELO = "VELAR Zabbix backup via ntfy"
ACAO_NOVA = "VELAR restic check B2 via ntfy"
TRIGGER = "Verificacao de integridade do backup B2 falhou ou esta atrasada"
TAGS = [{"tag": "component", "value": "backup"}, {"tag": "service", "value": "b2-check"}]
sessao = None


def api(metodo, params):
    cab = {"Content-Type": "application/json-rpc"}
    if sessao:
        cab["Authorization"] = "Bearer " + sessao
    corpo = json.dumps({"jsonrpc": "2.0", "method": metodo, "params": params, "id": 1}).encode()
    with urllib.request.urlopen(urllib.request.Request(API, corpo, cab), timeout=30) as r:
        resp = json.load(r)
    if "error" in resp:
        sys.exit(f"Erro da API em {metodo}: {resp['error'].get('data') or resp['error'].get('message')}")
    return resp["result"]


def limpar(obj):
    if isinstance(obj, dict):
        return {k: limpar(v) for k, v in obj.items() if k not in ("operationid", "actionid", "opmessageid")}
    if isinstance(obj, list):
        return [limpar(v) for v in obj]
    return obj


with open(glob.glob("/home/*/.local/share/velar-zabbix-pilot/.panel-password")[0]) as f:
    senha = f.read().strip()
sessao = api("user.login", {"username": "Admin", "password": senha})
del senha

hostid = api("host.get", {"filter": {"host": [HOST]}, "output": ["hostid"]})[0]["hostid"]
mestre = api("item.get", {"hostids": hostid, "filter": {"key_": MESTRE}, "output": ["itemid"]})
if not mestre:
    sys.exit(f"Item mestre {MESTRE} nao encontrado.")
mestre = mestre[0]["itemid"]


def js(campo):
    return f"var v = JSON.parse(value).b2_check.{campo}; return v === undefined ? null : v;"


ITENS = [
    ("velar.backup.b2_check.status", "Offsite B2 restic check: status", 1, "",
     [{"type": 12, "params": "$.b2_check.status", "error_handler": 0, "error_handler_params": ""}], "0"),
    ("velar.backup.b2_check.last_success", "Offsite B2 restic check: last success", 3, "unixtime",
     [{"type": 21, "params": js("last_success"), "error_handler": 0, "error_handler_params": ""}], "30d"),
    ("velar.backup.b2_check.age_seconds", "Offsite B2 restic check: age", 3, "s",
     [{"type": 21, "params": js("age_seconds"), "error_handler": 0, "error_handler_params": ""}], "30d"),
]
for chave, nome, tipo, unidade, prep, trends in ITENS:
    if api("item.get", {"hostids": hostid, "filter": {"key_": chave}, "output": ["itemid"]}):
        print(f"item {chave}: ja existe")
        continue
    api("item.create", {"hostid": hostid, "key_": chave, "name": nome, "type": 18, "master_itemid": mestre,
                        "value_type": tipo, "units": unidade, "history": "30d", "trends": trends,
                        "preprocessing": prep, "tags": TAGS})
    print(f"item {chave}: criado")

achado = api("trigger.get", {"hostids": hostid, "filter": {"description": TRIGGER}, "output": ["triggerid"]})
if achado:
    triggerid = achado[0]["triggerid"]
    print("regra: ja existe")
else:
    triggerid = api("trigger.create", {
        "description": TRIGGER, "priority": 3, "manual_close": 0, "tags": TAGS,
        "expression": f'last(/{HOST}/velar.backup.b2_check.status)<>"ok"'
                      f' or nodata(/{HOST}/velar.backup.b2_check.status,20m)=1',
        "comments": "restic check --read-data-subset=5% semanal (quarta 05:30). failed = ultima execucao falhou; "
                    "stale = mais de 8 dias sem sucesso; unknown = nunca rodou. Ver journalctl -u velar-b2-check."})["triggerids"][0]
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
        "recovery_operations": [{k: v for k, v in o.items() if k not in (
            "evaltype", "esc_period", "esc_step_from", "esc_step_to", "opconditions")}
            for o in limpar(m["recovery_operations"])]})
    print("acao ntfy: criada (copiou destinatarios e mensagem da acao de backup)")

api("user.logout", [])
