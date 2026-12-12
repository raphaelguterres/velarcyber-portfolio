# VELAR Command Center — Design System

**Data:** 12/12/2026. Proposta; nada implementado.

## 1. Ponto de partida

A identidade publicada da VELAR é **monocromática**: preto `#111`, painel `#1b1b1b`, papel `#f1f1ef`, linha `#3a3a3a`, Arial/Helvetica, títulos com espaçamento negativo e ícones SVG de traço fino (`site/home.css`) [V]. O Escritório usa outra paleta (petróleo/menta) e o `quadro/` uma terceira.

Decisão: o Command Center **herda a base monocromática do site** (preto, grafite, linha cinza, tipografia neutra) e adiciona **vermelho VELAR** como único acento de marca. Verde, âmbar e vermelho de estado são tokens **separados** do vermelho de marca para que "destaque" nunca seja confundido com "falha".

## 2. Tokens de cor

```css
:root {
  color-scheme: dark;

  /* Superfícies */
  --vc-bg:            #0a0a0b;  /* preto profundo — fundo da aplicação */
  --vc-surface-1:     #111112;  /* = --ink do site — painéis */
  --vc-surface-2:     #1b1b1c;  /* = --panel do site — cabeçalhos de painel, linhas zebra */
  --vc-surface-3:     #242426;  /* hover, campos */
  --vc-line:          #2e2e31;  /* divisórias */
  --vc-line-strong:   #3a3a3a;  /* = --line do site — bordas de foco/seleção */

  /* Texto */
  --vc-text:          #f1f1ef;  /* = --paper do site */
  --vc-text-muted:    #a6a6a3;
  --vc-text-faint:    #6f6f6c;  /* somente rótulos ≥ 12px e dados obsoletos */

  /* Marca */
  --vc-brand:         #e5262f;  /* vermelho VELAR — navegação ativa, foco, logotipo */
  --vc-brand-dim:     #4a1013;  /* fundo de item ativo */

  /* Estados operacionais (não usar para decoração) */
  --vc-ok:            #2fbf71;
  --vc-warn:          #f2b134;
  --vc-crit:          #ff4d4f;  /* mais claro e mais "quente" que o vermelho de marca */
  --vc-info:          #6aa8ff;
  --vc-unknown:       #8a8a8f;  /* sem dados / integração fora */
  --vc-stale:         #b48cff;  /* dado antigo */

  /* Severidade Zabbix (0–5) */
  --vc-sev-0: #8a8a8f; /* não classificada */
  --vc-sev-1: #6aa8ff; /* informação */
  --vc-sev-2: #f2d034; /* aviso */
  --vc-sev-3: #f2a134; /* média */
  --vc-sev-4: #ff6a3d; /* alta */
  --vc-sev-5: #ff2d55; /* desastre */
}
```

Regras:
- Estado **sempre** acompanhado de texto ou ícone de forma diferente (●, ▲, ■, ◆, ○), nunca apenas cor (daltonismo).
- Contraste: texto normal ≥ 4,5:1 sobre `--vc-surface-1`; `--vc-text-muted` mede ≈ 8:1 e `--vc-text-faint` ≈ 3,9:1 (por isso só em texto grande/secundário). Validar com ferramenta na fase 1.
- Vermelho de marca nunca preenche áreas grandes; no máximo barras de 2–3 px, ícones e foco.

## 3. Tipografia

| Uso | Família | Tamanho/altura | Peso |
| --- | --- | --- | --- |
| Interface | `"Inter", "Segoe UI", Arial, sans-serif` (Inter auto-hospedada, ~100 KB woff2, ou Arial sem custo) | 13/18 | 400/500 |
| Números e métricas | `"JetBrains Mono", "Cascadia Mono", Consolas, monospace` com `font-variant-numeric: tabular-nums` | 13–28 | 500 |
| Título de página | Interface | 20/26, `letter-spacing: -0.02em` | 600 |
| Rótulo de seção | Interface, maiúsculas | 11/14, `letter-spacing: .08em` | 600 |
| KPI | Mono | 28/32 | 500 |

Fontes **auto-hospedadas** (CSP `font-src 'self'`), nunca de CDN.

## 4. Espaçamento, bordas, sombras

- Escala base 4 px: `--vc-s1: 4px; --vc-s2: 8px; --vc-s3: 12px; --vc-s4: 16px; --vc-s5: 24px; --vc-s6: 32px`.
- Densidade alta: padding de painel 12 px, de célula 6×10 px, altura de linha de tabela 32 px.
- Raio: `--vc-radius: 4px` (componentes), `2px` (badges). Sem cantos muito arredondados.
- Sombras: praticamente nenhuma. Hierarquia por superfície (`surface-1/2/3`) e borda de 1 px. Única sombra: menus flutuantes `0 8px 24px rgb(0 0 0 / .5)`.
- Sem gradientes, sem glassmorphism, sem texturas.

## 5. Estados de componente

| Estado | Tratamento |
| --- | --- |
| Hover | `--vc-surface-3` |
| Foco | `outline: 2px solid var(--vc-brand); outline-offset: 2px` |
| Ativo (navegação) | barra esquerda 3 px `--vc-brand` + fundo `--vc-brand-dim` |
| Desabilitado | opacidade 0,45 + `cursor: not-allowed` |
| Carregando | esqueleto estático `--vc-surface-2` (sem shimmer contínuo) |
| Vazio | ícone de traço + frase objetiva ("Nenhum problema ativo desde 14:02") |
| Erro de integração | faixa no topo do painel com `--vc-unknown`, texto "Fonte X indisponível · última leitura HH:MM" |
| Obsoleto | valor com opacidade 0,6, selo "há 7 min" em `--vc-stale` |

## 6. Ícones

SVG inline próprios, traço 1,5 px, `stroke: currentColor`, grade 16/20 px — mesmo estilo de `site/home.css` (`.icon`). Conjunto mínimo: servidor, cpu, memória, disco, rede, contêiner, escudo, chave, banco, nuvem, sino, relógio, histórico, engrenagem, alerta, check, x, pausa. Sem biblioteca de ícones externa.

## 7. Componentes

| Componente | Descrição |
| --- | --- |
| `StatusDot` | 8 px, cor + forma por estado, `aria-label` com o estado. |
| `KpiTile` | Rótulo, valor mono, unidade, delta/tendência, mini-sparkline opcional, idade do dado, tooltip com fonte e chave Zabbix. |
| `Panel` | Cabeçalho (título, fonte, "atualizado há"), corpo, rodapé opcional. Altura definida pelo conteúdo, sem cartões gigantes. |
| `SeverityBadge` | Texto curto ("ALTA") + cor da severidade. |
| `DataTable` | Cabeçalho fixo, ordenação, filtro, linhas de 32 px, células numéricas alinhadas à direita, coluna de estado à esquerda. |
| `TimeRangePicker` | 1 h / 6 h / 24 h / 7 d / 30 d. |
| `SourceBanner` | Mostra estado de cada integração (Zabbix, Wazuh, coletores). |
| `Freshness` | "há 42 s" com `<time datetime>`; muda para âmbar/violeta ao ficar obsoleto. |
| `ConfirmDialog` | Ação operacional: descrição do efeito, campo de mensagem obrigatório, botão com o verbo exato. |
| `Toast` | Feedback de ação, 4 s, `role="status"`. |

## 8. Gráficos

- SVG gerado no próprio código (linha, área, barras) — suficiente para dezenas de séries com ≤ 1.500 pontos. Se o volume exigir, uPlot vendorizado (~45 KB) com SHA-256 registrado.
- Sempre com: eixo de tempo com fuso BRT, unidade no eixo Y, **linha de limite** da trigger correspondente (tracejada, cor da severidade), lacunas desenhadas como lacunas (nunca interpolar sobre ausência de dados).
- Paleta de séries: `--vc-text` (principal), `--vc-info`, `#9aa0a6`, `#c7a6ff`. Cores de estado reservadas para limites e alertas.
- Tooltip com valor, hora exata, fonte e idade.

## 9. Navegação e layout

- **Sidebar fixa à esquerda** (recomendada): 8 módulos cabem sem rolagem; colapsável para 56 px só com ícones. Abaixo de 900 px vira barra superior com menu.
- **Barra superior**: marca VELAR, ambiente (`PRODUÇÃO` em vermelho de marca / `DEV` em azul), relógio BRT, `SourceBanner` compacto, usuário.
- Grid de 12 colunas, gutter 12 px, largura máxima 1680 px; prioridade visual de cima para baixo: estado geral → problemas ativos → recursos → serviços → backup.

## 10. Movimento

- Transições de 120–160 ms só em hover/foco/abertura de painéis.
- Atualização de valor: realce de fundo de 600 ms, uma vez. Sem números "rolando", sem pulsos contínuos — exceto um único indicador de problema crítico ativo (pulso lento 2 s), desligado com `prefers-reduced-motion`.

## 11. Responsividade

| Largura | Layout |
| --- | --- |
| ≥ 1440 | Sidebar expandida, 4 KPIs por linha |
| 1024–1439 | Sidebar expandida, 3 KPIs |
| 768–1023 | Sidebar recolhida (ícones), 2 KPIs |
| < 768 | Barra superior + menu, 1 coluna, tabelas com colunas prioritárias e detalhe expansível |

O uso principal é desktop (NOC). Mobile serve para consulta rápida durante plantão.

## 12. Acessibilidade

- WCAG 2.2 AA como meta. Navegação completa por teclado, ordem de foco lógica, `skip link`.
- Regiões `aria-live="polite"` só para mudanças relevantes (novo problema, integração caiu) — não para cada atualização de métrica.
- Tabelas com `<th scope>`; gráficos com resumo textual e tabela alternativa.
- `prefers-reduced-motion` e `prefers-contrast: more` respeitados.

## 13. O que não fazer

Avatares, mascotes, personagens, planta 2.5D, gradientes, vidro fosco, contadores animados, gráficos sem unidade, números de exemplo em produção, cor como único sinal.
