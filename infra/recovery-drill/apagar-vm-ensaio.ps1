# VELAR SEC-03 - fim do ensaio: guarda o resultado e apaga a VM descartavel.
# Copia /root/velar-ensaio-resultado.json (sem segredos) para privado/sec03-ensaio/,
# pede que se digite APAGAR e remove o grupo de recursos inteiro, com o disco.
# Depois, remova o peer vm-velar-recovery-sec03 em app.netbird.io > Peers.
$ErrorActionPreference = 'Continue'
$az = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'
$rg = 'rg-velar-recovery-sec03'
$vm = 'vm-velar-recovery-sec03'
$saidaDir = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'privado\sec03-ensaio'
New-Item -ItemType Directory -Force $saidaDir | Out-Null

if ((& $az group exists -n $rg) -ne 'true') { Write-Output "O grupo $rg ja nao existe."; exit 0 }

$vmExiste = (& $az vm list -g $rg --query "length([?name=='$vm'])" -o tsv) -eq '1'
if ($vmExiste) {
    $saida = (& $az vm run-command invoke -g $rg -n $vm --command-id RunShellScript `
        --scripts 'cat /root/velar-ensaio-resultado.json 2>/dev/null || echo SEM_RESULTADO' `
        --query 'value[0].message' -o tsv 2>$null) -join "`n"
    $json = [regex]::Match($saida, '(?s)\{.*\}').Value
    if ($json) {
        $arquivo = Join-Path $saidaDir "resultado-vm-$((Get-Date).ToString('yyyyMMddTHHmmss')).json"
        Set-Content -Path $arquivo -Value $json -Encoding utf8
        Write-Output "Resultado guardado em $arquivo"
    } else {
        Write-Output 'A VM nao tem resultado do ensaio (o ensaio nao terminou ou nao rodou).'
    }
}

$confirma = Read-Host "Digite APAGAR para remover o grupo $rg inteiro"
if ($confirma -cne 'APAGAR') { Write-Output 'Nada foi apagado.'; exit 1 }
$tempos = Join-Path $saidaDir 'tempos.json'
Add-Content -Path $tempos -Encoding utf8 -Value (@{ fase = 'inicio-remocao'; utc = [DateTimeOffset]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffZ') } | ConvertTo-Json -Compress)
& $az group delete -n $rg --yes -o none
if ((& $az group exists -n $rg) -eq 'true') { throw "O grupo $rg ainda existe. Confira no portal do Azure." }
Write-Output "Grupo $rg removido, com a VM e o disco."
Write-Output 'Falta remover o peer vm-velar-recovery-sec03 em app.netbird.io > Peers.'
