# M2 · Rastreabilidade de uma dependência no SBOM da VELAR

**Revisão documental de 05/12/2026.** A rastreabilidade abaixo permanece ligada ao SBOM do ensaio original. A atualização das imagens do CI tem registro próprio no PR #21. [DevSecOps](DEVSECOPS.md)

**Data da conferência** 24/11/2026 · **Estado** Evidência aceita pelo proprietário

O componente escolhido é o **Next.js**, dependência direta do portal VELAR. O cruzamento usa o manifesto e o lockfile da revisão `eebd994` da branch `main` do portal e um export do Dependency Graph do mesmo repositório emitido em 24/11/2026 às 14h46min47s, horário de São Paulo.

| Fonte | Onde consultar | Valor encontrado |
| --- | --- | --- |
| Manifesto | `package.json` → `dependencies.next` | `16.4.6` |
| Lockfile | `package-lock.json` → `packages["node_modules/next"].version` | `16.4.6` |
| SBOM SPDX 2.3 | `sbom.packages[]`, entrada com PURL `pkg:npm/next@16.4.6` | `name: next`, `versionInfo: 16.4.6`, `SPDXID: SPDXRef-npm-next-16.4.6-426344` |

[Manifesto na revisão conferida](https://github.com/raphaelguterres/velar-security-portal/blob/eebd9949cd90f1bccf2ec26eae5fa268ac158ed1/package.json) · [Lockfile na revisão conferida](https://github.com/raphaelguterres/velar-security-portal/blob/eebd9949cd90f1bccf2ec26eae5fa268ac158ed1/package-lock.json) · [Inventário no GitHub](https://github.com/raphaelguterres/velar-security-portal/network/dependencies)

## Evidência

O recorte abaixo preserva os campos da entrada usada na comparação.

```json
{
  "name": "next",
  "versionInfo": "16.4.6",
  "SPDXID": "SPDXRef-npm-next-16.4.6-426344",
  "externalRefs": [
    {
      "referenceCategory": "PACKAGE-MANAGER",
      "referenceType": "purl",
      "referenceLocator": "pkg:npm/next@16.4.6"
    }
  ]
}
```

A versão declarada, a versão fixada e a versão inventariada coincidiram. A conferência cobre o manifesto, o lockfile e o Dependency Graph do portal. A checagem do pacote instalado no ambiente implantado é uma verificação distinta.

## Aceite

- [x] <!-- office-step: M2-2-2 --> Em 24/11/2026, o proprietário aceitou neste chat a rastreabilidade do Next.js `16.4.6` do manifesto e do lockfile até a entrada no SBOM como evidência deste passo do M2.
