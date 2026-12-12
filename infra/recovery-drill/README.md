# Ensaio de reconstrução da VPS (SEC-03)

Scripts para medir o RTO e o RPO reconstruindo os serviços da VELAR numa VM descartável do Azure, a partir do backup no Backblaze B2. As metas, o método e os resultados estão em [docs/RTO-RPO.md](../../docs/RTO-RPO.md).

## Antes de começar

- `az login` na assinatura Azure for Students, com 2 vCPU livres na cota de Chile Central. A central Wazuh da SEC-06 usa 4 das 6, então o ensaio precisa terminar, com a VM apagada, antes da etapa 7 da SEC-06.
- Uma chave SSH só para o ensaio: `ssh-keygen -t ed25519 -f $HOME\.ssh\velar_recovery_sec03_ed25519`.
- Uma setup key do NetBird **One-off**, com validade de 1 dia, num grupo cuja ACL só deixe o PC do operador abrir a TCP 22 da VM.
- No cofre de senhas: o ID e a chave de **leitura** do B2 e a senha do repositório Restic.
- Para medir o portal: a imagem da versão em produção publicada no GHCR, fixada por digest, e um token só com `read:packages`.

## Passo a passo

O cronômetro começa no primeiro script e cada fase grava um marco em `privado/sec03-ensaio/tempos.json`, fora do Git.

1. **Fases 1 e 2: máquina e ferramentas.** No PowerShell do operador:
   ```powershell
   .\infra\recovery-drill\criar-vm-ensaio.ps1
   ```
   O script cria o grupo `rg-velar-recovery-sec03`, com orçamento de US$ 5, e a VM sem IP público. Ele recusa seguir se encontrar IP público, NSG na placa de rede ou regra de entrada liberada. Depois instala Docker, Restic 0.16.4 e as imagens fixadas por digest, e clona os scripts públicos num commit fixo.
2. **Fase 3: acesso.**
   ```powershell
   .\infra\recovery-drill\entrar-netbird-ensaio.ps1
   ```
   O script pede a setup key sem eco, coloca a VM no NetBird e abre o SSH.
3. **Fases 4 e 5: dados e serviços.** No terminal da VM:
   ```sh
   sudo /opt/velar-recovery/infra/recovery-drill/ensaio.sh
   ```
   O script pede o endereço do repositório e as três credenciais, uma vez cada e sem eco. Então:
   - lê os snapshots do B2 e calcula o RPO;
   - restaura o último snapshot e confere os hashes;
   - sobe portal, PostgreSQL, site e API em containers sem porta publicada e testa cada um.

   O resultado, sem segredos, fica em `/root/velar-ensaio-resultado.json`.
4. **Fim.** No PowerShell do operador:
   ```powershell
   .\infra\recovery-drill\apagar-vm-ensaio.ps1
   ```
   O script copia o resultado para `privado/sec03-ensaio/`, pede que se digite `APAGAR` e remove o grupo inteiro, com a VM e o disco. Depois, remova o peer da VM no painel do NetBird.

## Segurança

- A VM recebe dados reais de produção. Ela não tem IP público, só aceita SSH pelo NetBird e é apagada no fim, junto com o disco.
- As credenciais não passam pelo Git, pelo chat nem por argumento de linha de comando. A setup key do NetBird vai para a VM por parâmetro do `run-command`, como no método da central Wazuh.
- Os validadores de `scripts/recovery/` só aceitam rodar fora do PC numa VM do Azure com o nome `vm-velar-recovery*` e a marca `/etc/velar-recovery-lab` com `velar-recovery-azure`.
