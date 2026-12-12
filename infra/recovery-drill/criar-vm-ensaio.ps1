# VELAR SEC-03 - VM descartavel para o ensaio de reconstrucao (RTO e RPO).
# Cria um grupo de recursos proprio com orcamento, rede privada e uma VM sem IP
# publico. Marca o inicio do cronometro do ensaio (fase 1) e prepara a VM (fase 2).
# Metodo e metas: docs/RTO-RPO.md.
#
# Pre-requisitos:
# - az login na assinatura "Azure for Students";
# - chave publica dedicada em $HOME\.ssh\velar_recovery_sec03_ed25519.pub
#   (ssh-keygen -t ed25519 -f $HOME\.ssh\velar_recovery_sec03_ed25519);
# - 2 vCPU livres na cota da regiao. A central Wazuh da SEC-06 usa 4 das 6.
#   Rode o ensaio e apague a VM antes da etapa 7 da SEC-06, que recria a central.
param(
    [string]$Commit   # commit do velarcyber-portfolio com os scripts; padrao: main atual
)
$ErrorActionPreference = 'Continue'   # o az escreve avisos no stderr
$az     = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'
$rg     = 'rg-velar-recovery-sec03'
$local  = 'chilecentral'
$vm     = 'vm-velar-recovery-sec03'
$tamanhos = @('Standard_B2s', 'Standard_B2ls_v2', 'Standard_B2als_v2')   # 2 vCPU, 4 GiB
$imagem = 'Canonical:ubuntu-24_04-lts:server:latest'
$chave  = "$HOME\.ssh\velar_recovery_sec03_ed25519.pub"
$tags   = @('projeto=velar', 'finalidade=sec03-ensaio-reconstrucao-temporario')
$raiz   = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$saidaDir = Join-Path $raiz 'privado\sec03-ensaio'
$tempos = Join-Path $saidaDir 'tempos.json'

function Write-Marco([string]$fase) {
    $agora = [DateTimeOffset]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    $linha = @{ fase = $fase; utc = $agora } | ConvertTo-Json -Compress
    Add-Content -Path $tempos -Value $linha -Encoding utf8
    Write-Output "MARCO $fase $agora"
}

if ((& $az account show --query name -o tsv) -ne 'Azure for Students') {
    throw 'A assinatura ativa nao e a Azure for Students.'
}
if (-not (Test-Path $chave)) { throw "Falta a chave publica $chave (veja o cabecalho)." }
$usoCotas = & $az vm list-usage -l $local --query "[?name.value=='cores'].[currentValue,limit]" -o tsv
$uso, $limite = ($usoCotas -split '\s+') | ForEach-Object { [int]$_ }
if ($limite - $uso -lt 2) {
    throw "Cota sem 2 vCPU livres em $local (em uso: $uso de $limite). Espere a SEC-06 liberar a cota."
}
if (-not $Commit) {
    $Commit = ((git ls-remote https://github.com/raphaelguterres/velarcyber-portfolio.git refs/heads/main) -split '\s+')[0]
}
if ($Commit -notmatch '^[0-9a-f]{40}$') { throw 'Commit invalido: use o SHA completo do velarcyber-portfolio.' }

New-Item -ItemType Directory -Force $saidaDir | Out-Null
if (Test-Path $tempos) { Move-Item $tempos "$tempos.$((Get-Date).ToString('yyyyMMddTHHmmss')).bak" }
Write-Marco 'inicio-fase1-maquina'

& $az group create -n $rg -l $local --tags $tags -o none
# Orcamento de US$ 5 no grupo: o ensaio custa centavos, isto e so a rede de seguranca.
$inicioMes = (Get-Date -Day 1).ToString('yyyy-MM-dd')
$fimMes = (Get-Date -Day 1).AddMonths(1).AddDays(-1).ToString('yyyy-MM-dd')
& $az consumption budget create --budget-name orcamento-sec03-ensaio --resource-group $rg `
    --amount 5 --category cost --time-grain monthly --start-date $inicioMes --end-date $fimMes -o none 2>$null
& $az network nsg create -g $rg -n nsg-velar-recovery-sec03 -l $local --tags $tags -o none
& $az network vnet create -g $rg -n vnet-velar-recovery-sec03 -l $local `
    --address-prefixes 10.61.0.0/24 --tags $tags -o none
& $az network vnet subnet create -g $rg --vnet-name vnet-velar-recovery-sec03 -n snet-ensaio `
    --address-prefixes 10.61.0.0/26 --network-security-group nsg-velar-recovery-sec03 `
    --default-outbound-access true -o none

$criada = $false
foreach ($tamanho in $tamanhos) {
    Write-Output "Tentando $tamanho em $local"
    $saida = & $az vm create -g $rg -n $vm -l $local --size $tamanho --image $imagem `
        --admin-username velaradmin --ssh-key-values $chave `
        --vnet-name vnet-velar-recovery-sec03 --subnet snet-ensaio `
        --public-ip-address '""' --nsg '""' `
        --os-disk-size-gb 64 --storage-sku StandardSSD_LRS `
        --os-disk-delete-option Delete --nic-delete-option Delete `
        --tags $tags -o json 2>&1 | ForEach-Object { "$_" }
    if (($saida -join "`n") -match '"powerState": "VM running"') {
        Write-Output "Criada com $tamanho"
        $criada = $true
        break
    }
    $saida | Select-String 'Code: SkuNotAvailable|QuotaExceeded' | Select-Object -First 1
}
if (-not $criada) { throw "Nenhum tamanho disponivel. Apague o grupo: az group delete -n $rg --yes" }

# Mesmo cuidado da central Wazuh: o '""' so vira vazio no PowerShell 5.1. O resultado e conferido.
$ipPublico = (& $az vm show -d -g $rg -n $vm --query publicIps -o tsv) -join ''
$nsgDaNic  = (& $az network nic list -g $rg --query "[?virtualMachine && ends_with(virtualMachine.id, '/$vm')].networkSecurityGroup.id" -o tsv) -join ''
$entradas  = (& $az network nsg rule list -g $rg --nsg-name nsg-velar-recovery-sec03 --query "length([?direction=='Inbound' && access=='Allow'])" -o tsv) -join ''
if ($ipPublico.Trim() -or $nsgDaNic.Trim() -or $entradas.Trim() -ne '0') {
    throw ("A VM NAO ficou privada (IP publico: '$ipPublico'; NSG na NIC: '$nsgDaNic'; " +
           "regras de entrada: '$entradas'). Apague antes de seguir: az group delete -n $rg --yes")
}
Write-Output 'Conferido: sem IP publico, sem NSG na NIC e sem regra de entrada liberada.'
Write-Marco 'fim-fase1-maquina'

# Fase 2: ferramentas. O script vai inteiro por run-command, como texto do repositorio.
Write-Marco 'inicio-fase2-ferramentas'
$preparo = Join-Path $PSScriptRoot 'preparar-vm.sh'
$resultado = (& $az vm run-command invoke -g $rg -n $vm --command-id RunShellScript `
    --scripts "@$preparo" --parameters "VELAR_COMMIT=$Commit" `
    --query 'value[].message' -o tsv 2>$null) -join "`n"
# O run-command devolve sucesso mesmo quando o script falha: vale a linha PREPARO_OK.
$resultado -split "`n" | Select-String 'PREPARO_' | ForEach-Object { Write-Output $_.Line }
if ($resultado -notmatch 'PREPARO_OK') { throw 'O preparo da VM nao terminou. Veja a saida acima.' }
Write-Marco 'fim-fase2-ferramentas'
Write-Output "Proximo passo: .\infra\recovery-drill\entrar-netbird-ensaio.ps1"
