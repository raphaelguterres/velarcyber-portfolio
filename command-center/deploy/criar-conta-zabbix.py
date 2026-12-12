#!/usr/bin/env python3
"""VELAR Command Center - cria no Zabbix da VPS a conta so de leitura e o token do painel.

Passos 1 e 2 de docs/command-center/VELAR_PROXIMOS_PASSOS.md, feitos pela API local
(127.0.0.1:18080) em vez da interface. Rodar como root na VPS.

Cria, se ainda nao existirem:
  - grupo de hosts "VELAR Command Center (escopo)" com VELAR VPS e VELAR public website;
  - funcao "VELAR Command Center (leitura)": sem interface, sem acoes, API em lista
    de permissao com host.get, item.get, problem.get e trigger.get;
  - grupo de usuarios "velar-command-center": interface desabilitada, leitura so no grupo acima;
  - usuario "svc-command-center" com senha aleatoria que ninguem ve (so o token e usado);
  - token "command-center-vps" com validade de 90 dias.

O token vai direto para /etc/velar-command-center/credentials/zabbix-token (0400 root),
o caminho do LoadCredential da unidade systemd. Ele nunca aparece na tela.
No fim, o script testa o token: deve ver os 2 hosts e ter user.get recusado.
Pode rodar de novo: o que existe e mantido. Com --renovar, gera um token novo.
"""
import getpass
import glob
import json
import os
import secrets
import sys
import time
import urllib.request

API = "http://127.0.0.1:18080/api_jsonrpc.php"
HOSTS = ["VELAR VPS", "VELAR public website"]
GRUPO_HOSTS = "VELAR Command Center (escopo)"
FUNCAO = "VELAR Command Center (leitura)"
# apiinfo.version nao entra: o Zabbix o atende sem login e recusa o metodo em lista de funcao.
METODOS = ["host.get", "item.get", "problem.get", "trigger.get"]
GRUPO_USUARIOS = "velar-command-center"
USUARIO = "svc-command-center"
TOKEN_NOME = "command-center-vps"
VALIDADE_DIAS = 90
DIR = "/etc/velar-command-center"
ARQUIVO = DIR + "/credentials/zabbix-token"
renovar = "--renovar" in sys.argv


def chamar(metodo, params, chave=None, falhar=True):
    corpo = json.dumps({"jsonrpc": "2.0", "method": metodo, "params": params, "id": 1}).encode()
    cab = {"Content-Type": "application/json-rpc"}
    if chave:
        cab["Authorization"] = "Bearer " + chave
    with urllib.request.urlopen(urllib.request.Request(API, corpo, cab), timeout=15) as r:
        resp = json.load(r)
    if "error" in resp:
        if not falhar:
            return None
        sys.exit(f"Erro da API em {metodo}: {resp['error'].get('data') or resp['error'].get('message')}")
    return resp["result"]


if os.geteuid() != 0:
    sys.exit("Rode como root: o token e gravado em " + DIR)

usuario = input("Usuario administrador do Zabbix [Admin]: ").strip() or "Admin"
arquivos = glob.glob("/root/.local/share/velar-zabbix-pilot/.panel-password") + \
    glob.glob("/home/*/.local/share/velar-zabbix-pilot/.panel-password")
if arquivos:
    with open(arquivos[0]) as f:
        senha = f.read().strip()
    print(f"Senha lida de {arquivos[0]}")
else:
    senha = getpass.getpass("Senha do Zabbix (nao aparece): ")
sessao = chamar("user.login", {"username": usuario, "password": senha})
del senha


def api(metodo, params):
    return chamar(metodo, params, sessao)


# 1. Grupo de hosts so com os dois hosts do painel.
hosts = api("host.get", {"filter": {"host": HOSTS}, "output": ["hostid", "host"]})
achados = {h["host"]: h["hostid"] for h in hosts}
faltando = [h for h in HOSTS if h not in achados]
if faltando:
    sys.exit(f"Hosts nao encontrados: {', '.join(faltando)}")
print("hosts: " + ", ".join(f"{n} = {i}" for n, i in achados.items()))

grupo = api("hostgroup.get", {"filter": {"name": [GRUPO_HOSTS]}, "output": ["groupid"]})
if grupo:
    groupid = grupo[0]["groupid"]
    print("grupo de hosts: ja existe")
else:
    groupid = api("hostgroup.create", {"name": GRUPO_HOSTS})["groupids"][0]
    print("grupo de hosts: criado")
api("hostgroup.massadd", {"groups": [{"groupid": groupid}],
                          "hosts": [{"hostid": i} for i in achados.values()]})

# 2. Funcao: so API, em lista de permissao.
funcao = api("role.get", {"filter": {"name": [FUNCAO]}, "output": ["roleid"]})
if funcao:
    roleid = funcao[0]["roleid"]
    print("funcao: ja existe")
else:
    roleid = api("role.create", {"name": FUNCAO, "type": 1, "rules": {
        "ui.default_access": 0, "modules.default_access": 0, "actions.default_access": 0,
        "api.access": 1, "api.mode": 1, "api": METODOS}})["roleids"][0]
    print("funcao: criada")

# 3. Grupo de usuarios: sem interface, leitura so no grupo de hosts do painel.
ug = api("usergroup.get", {"filter": {"name": [GRUPO_USUARIOS]}, "output": ["usrgrpid"]})
if ug:
    usrgrpid = ug[0]["usrgrpid"]
    print("grupo de usuarios: ja existe")
else:
    usrgrpid = api("usergroup.create", {"name": GRUPO_USUARIOS, "gui_access": 3,
                                        "hostgroup_rights": [{"id": groupid, "permission": 2}]})["usrgrpids"][0]
    print("grupo de usuarios: criado")

# 4. Usuario de servico com senha aleatoria descartada.
u = api("user.get", {"filter": {"username": [USUARIO]}, "output": ["userid"]})
if u:
    userid = u[0]["userid"]
    print("usuario: ja existe")
else:
    userid = api("user.create", {"username": USUARIO, "passwd": secrets.token_urlsafe(32) + "!a9",
                                 "roleid": roleid, "usrgrps": [{"usrgrpid": usrgrpid}]})["userids"][0]
    print("usuario: criado (senha aleatoria, nao guardada)")

# 5. Token com validade, gravado direto no arquivo.
tk = api("token.get", {"filter": {"name": [TOKEN_NOME], "userid": userid}, "output": ["tokenid", "expires_at"]})
if tk and os.path.exists(ARQUIVO) and not renovar:
    tokenid = tk[0]["tokenid"]
    print("token: ja existe e o arquivo ja esta gravado (use --renovar para gerar outro)")
    chave = None
else:
    expira = int(time.time()) + VALIDADE_DIAS * 86400
    if tk:
        tokenid = tk[0]["tokenid"]
        api("token.update", {"tokenid": tokenid, "expires_at": expira, "status": 0})
    else:
        tokenid = api("token.create", {"name": TOKEN_NOME, "userid": userid, "expires_at": expira,
                                       "status": 0})["tokenids"][0]
    chave = api("token.generate", [tokenid])[0]["token"]
    os.makedirs(DIR + "/credentials", mode=0o750, exist_ok=True)
    os.chmod(DIR, 0o750)
    os.chmod(DIR + "/credentials", 0o750)
    fd = os.open(ARQUIVO + ".novo", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o400)
    with os.fdopen(fd, "w") as f:
        f.write(chave + "\n")
    os.replace(ARQUIVO + ".novo", ARQUIVO)
    print(f"token: gravado em {ARQUIVO} (0400), validade ate "
          + time.strftime("%d/%m/%Y", time.localtime(expira)))

api("user.logout", [])

# 6. Teste com o proprio token: le os 2 hosts e nao pode chamar metodo fora da lista.
if chave is None:
    with open(ARQUIVO) as f:
        chave = f.read().strip()
vistos = chamar("host.get", {"output": ["host"]}, chave)
print("teste host.get: " + str(len(vistos)) + " hosts visiveis (" + ", ".join(h["host"] for h in vistos) + ")")
recusado = chamar("user.get", {"output": ["userid"]}, chave, falhar=False) is None
print("teste user.get: " + ("recusado, como esperado" if recusado else "PERMITIDO - revise a funcao"))
del chave
st = os.stat(ARQUIVO)
print(f"arquivo: modo {oct(st.st_mode & 0o777)}, dono uid {st.st_uid}")
