# VELAR SEC-06 - central Wazuh temporaria no Azure for Students.
# Cria rede privada, NSG sem entrada da internet e a VM sem IP publico.
# Custo e aceite: docs/CONTINUOUS-MONITORING.md (central temporaria no Azure).
# Pre-requisitos: az login na assinatura "Azure for Students", o grupo
# rg-velar-wazuh-sec06 com orcamento e a chave publica dedicada em
# $HOME\.ssh\velar_wazuh_sec06_ed25519.pub.
#
# Em 11/12/2026, Brazil South recusou B4als_v2, B4as_v2, B4ls_v2 e F4s_v2 por
# capacidade (SkuNotAvailable). A regiao passou a ser Chile Central, permitida
# pela politica da assinatura e mais barata que Brazil South.

$ErrorActionPreference = 'Continue'   # o az escreve avisos no stderr
$az = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'

$rg       = 'rg-velar-wazuh-sec06'
$local    = 'chilecentral'
$vm       = 'vm-velar-wazuh-sec06'
$tamanhos = @('Standard_B4ls_v2', 'Standard_B4as_v2', 'Standard_B4als_v2')   # 4 vCPU, 8 GiB
$imagem   = 'Canonical:ubuntu-24_04-lts:server:latest'
$chave    = "$HOME\.ssh\velar_wazuh_sec06_ed25519.pub"
$tags     = @('projeto=velar', 'finalidade=sec06-central-wazuh-temporaria')

if ((& $az account show --query name -o tsv) -ne 'Azure for Students') {
    throw 'A assinatura ativa nao e a Azure for Students.'
}

# Rede privada. A saida padrao fica ligada so para baixar pacotes e falar com o NetBird.
& $az network nsg create -g $rg -n nsg-velar-wazuh-sec06 -l $local --tags $tags -o none
& $az network vnet create -g $rg -n vnet-velar-wazuh-sec06 -l $local `
    --address-prefixes 10.60.0.0/24 --tags $tags -o none
& $az network vnet subnet create -g $rg --vnet-name vnet-velar-wazuh-sec06 -n snet-central `
    --address-prefixes 10.60.0.0/26 --network-security-group nsg-velar-wazuh-sec06 `
    --default-outbound-access true -o none

# VM sem IP publico. Administracao por "az vm run-command" e depois pelo NetBird.
foreach ($tamanho in $tamanhos) {
    Write-Output "Tentando $tamanho em $local"
    $saida = & $az vm create -g $rg -n $vm -l $local --size $tamanho --image $imagem `
        --admin-username velaradmin --ssh-key-values $chave `
        --vnet-name vnet-velar-wazuh-sec06 --subnet snet-central `
        --public-ip-address '""' --nsg '""' `
        --os-disk-size-gb 64 --storage-sku StandardSSD_LRS `
        --os-disk-delete-option Delete --nic-delete-option Delete `
        --tags $tags -o json 2>&1 | ForEach-Object { "$_" }
    if (($saida -join "`n") -match '"powerState": "VM running"') {
        Write-Output "Criada com $tamanho"
        & $az vm show -d -g $rg -n $vm --query '{estado:powerState, ipPrivado:privateIps, ipPublico:publicIps, regiao:location, tamanho:hardwareProfile.vmSize}' -o table
        break
    }
    $saida | Select-String 'Code: SkuNotAvailable|QuotaExceeded' | Select-Object -First 1
}

# A rede privada depende de o az receber '""' como vazio. Isso vale no PowerShell 5.1, mas a
# passagem de argumentos mudou no PowerShell 7.3+, e um argumento perdido faz o az criar IP
# publico e um NSG com a porta 22 aberta. Por isso o resultado e conferido, nao presumido.
$ipPublico = (& $az vm show -d -g $rg -n $vm --query publicIps -o tsv) -join ''
$nsgDaNic  = (& $az network nic list -g $rg --query "[?virtualMachine && ends_with(virtualMachine.id, '/$vm')].networkSecurityGroup.id" -o tsv) -join ''
$entradas  = (& $az network nsg rule list -g $rg --nsg-name nsg-velar-wazuh-sec06 --query "length([?direction=='Inbound' && access=='Allow'])" -o tsv) -join ''
if ($ipPublico.Trim() -or $nsgDaNic.Trim() -or $entradas.Trim() -ne '0') {
    throw ("A central NAO ficou privada (IP publico: '$ipPublico'; NSG na NIC: '$nsgDaNic'; " +
           "regras de entrada liberadas: '$entradas'). Apague a VM e o IP publico antes de seguir: " +
           "az vm delete -g $rg -n $vm --yes")
}
Write-Output 'Conferido: sem IP publico, sem NSG na NIC e sem regra de entrada liberada.'
