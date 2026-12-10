# M2 · Verificação de segredos e arquivos sensíveis no CI da VELAR

**Revisão documental de 05/12/2026.** O controle dos arquivos sensíveis tem evidência no CI. A correção do build e do scan das imagens do Sprint 01 entrou na `main` pelo PR #21. A obrigatoriedade do gate segue no SEC-05. [DevSecOps](DEVSECOPS.md) · [Painel de segurança](PENDENCIAS-SEGURANCA.md)

Os caminhos de ferramentas exibidos sem link referem-se à cópia local usada nas verificações.

**Data do inventário** 24/11/2026 · **Estado** Evidência aceita pelo proprietário

## Controle inventariado

| Item | Registro |
| --- | --- |
| Repositório | Site institucional da VELAR |
| Workflow e job | `Private site checks` → `security-baseline` |
| Etapa | `Reject accidental secrets and data files` |
| Gatilhos da revisão executada | Push na `main` e pull requests |
| O que verifica | Nomes e extensões de arquivos associados a chaves, credenciais e bancos locais. Também verifica padrões de credenciais em extensões de texto selecionadas, abaixo do limite de tamanho definido na etapa. |
| Resultado esperado | Com zero ocorrências da heurística, o script termina com código `0` e a etapa passa. Ao encontrar um arquivo ou padrão previsto, lista os caminhos afetados e retorna código `1`, o que falha a etapa. |

A configuração é a do commit executado. Nesse commit, o script Python estava embutido no YAML. Na cópia local, a etapa com o mesmo nome chama `infra/check_repository.py`. [Workflow no commit executado](https://github.com/raphaelguterres/velarcyber-website/blob/27dce4388b74617f578fecc22f5a85f56006c087/.github/workflows/site-security.yml#L23-L48) · [Workflow local](../.github/workflows/site-security.yml) · Verificador local (`infra/check_repository.py`)

## Execução existente

| Campo | Evidência sanitizada |
| --- | --- |
| Execução | GitHub Actions `45306525739` |
| Revisão | `27dce43`, push na `main` |
| Horário da etapa | 23/11/2026 às 22h38min35s, horário de São Paulo |
| Resultado observado | Etapa 4, `Reject accidental secrets and data files`, com conclusão `success`. O job `security-baseline` também concluiu com `success`. |

A evidência usa os metadados do job e da etapa, com o escopo limitado às regras do verificador e aos arquivos da revisão executada. [Execução no GitHub Actions](https://github.com/raphaelguterres/velarcyber-website/actions/runs/45306525739) · [Job verificado](https://github.com/raphaelguterres/velarcyber-website/actions/runs/45306525739/job/138151600910)

## Aceite

- [x] <!-- office-step: M2-2-1 --> Em 24/11/2026, o proprietário aceitou neste chat o inventário da etapa, o resultado esperado e os metadados sanitizados da execução como evidência do passo de CI do M2.
