# VELAR SEC-06 - coloca a VM da central Wazuh no NetBird.
# Rode no PowerShell do operador. A chave de configuracao e pedida na hora,
# nao aparece na tela e nao fica salva em arquivo nem no historico.
# Crie antes, em app.netbird.io > Setup Keys, uma chave One-off com validade de 1 dia.

$ErrorActionPreference = 'Continue'
$az = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'

$seguro = Read-Host 'Cole a setup key do NetBird' -AsSecureString
$chave  = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro))
if ($chave -notmatch '^[A-Za-z0-9-]{20,}$') { throw 'A chave nao parece uma setup key do NetBird.' }

# Uma linha so: o az.cmd e um arquivo .bat e corta o argumento na primeira quebra de linha.
# Sem aspas duplas, que o PowerShell 5.1 nao repassa direito ao .cmd. A chave ja foi validada acima.
$script = "set -eu; command -v netbird >/dev/null || (curl -fsSL https://pkgs.netbird.io/install.sh | sh >/tmp/netbird-install.log 2>&1); netbird up --setup-key `$NB_SETUP_KEY --hostname vm-velar-wazuh-sec06 >/dev/null; sleep 5; netbird status | grep -E 'Management|Signal|NetBird IP|FQDN|Peers count'"

& $az vm run-command invoke -g rg-velar-wazuh-sec06 -n vm-velar-wazuh-sec06 `
    --command-id RunShellScript --scripts $script --parameters "NB_SETUP_KEY=$chave" `
    --query 'value[].message' -o tsv 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "az terminou com codigo $LASTEXITCODE" }

Remove-Variable chave, seguro
