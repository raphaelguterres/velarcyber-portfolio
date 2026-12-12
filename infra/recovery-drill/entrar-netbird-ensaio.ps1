# VELAR SEC-03 - fase 3 do ensaio: coloca a VM descartavel no NetBird.
# Mesmo metodo da central Wazuh (infra/wazuh/sec06-azure/entrar-netbird.ps1).
# Crie antes, em app.netbird.io > Setup Keys, uma chave One-off com validade de 1 dia,
# num grupo cuja ACL deixe so o PC do operador abrir a TCP 22 da VM.
# A chave e pedida na hora, nao aparece na tela e nao fica salva em arquivo nem no historico.
$ErrorActionPreference = 'Continue'
$az = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'
$rg = 'rg-velar-recovery-sec03'
$vm = 'vm-velar-recovery-sec03'
$tempos = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'privado\sec03-ensaio\tempos.json'

function Write-Marco([string]$fase) {
    $agora = [DateTimeOffset]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    Add-Content -Path $tempos -Value (@{ fase = $fase; utc = $agora } | ConvertTo-Json -Compress) -Encoding utf8
    Write-Output "MARCO $fase $agora"
}

$seguro = Read-Host 'Cole a setup key do NetBird' -AsSecureString
Write-Marco 'inicio-fase3-acesso'
$chave = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro))
if ($chave -notmatch '^[A-Za-z0-9-]{20,}$') { throw 'A chave nao parece uma setup key do NetBird.' }
# Uma linha so: o az.cmd e um arquivo .bat e corta o argumento na primeira quebra de linha.
$script = "set -eu; command -v netbird >/dev/null || (curl -fsSL https://pkgs.netbird.io/install.sh | sh >/tmp/netbird-install.log 2>&1); netbird up --setup-key `$NB_SETUP_KEY --hostname $vm >/tmp/netbird-up.log 2>&1; netbird status | grep -E '^(Management|NetBird IP):'"
$saida = (& $az vm run-command invoke -g $rg -n $vm `
    --command-id RunShellScript --scripts $script --parameters "NB_SETUP_KEY=$chave" `
    --query 'value[].message' -o tsv 2>$null) -join "`n"
Remove-Variable chave, seguro
$ip = [regex]::Match($saida, 'NetBird IP:\s*([0-9.]+)').Groups[1].Value
if (-not $ip) { throw 'A VM nao entrou no NetBird. Confira a setup key e rode de novo.' }
Write-Output "VM no NetBird com o IP $ip. Abrindo o SSH para o ensaio..."
Write-Output "No terminal da VM, rode: sudo /opt/velar-recovery/infra/recovery-drill/ensaio.sh"
Write-Marco 'fim-fase3-acesso'
ssh -i "$HOME\.ssh\velar_recovery_sec03_ed25519" -o StrictHostKeyChecking=accept-new "velaradmin@$ip"
