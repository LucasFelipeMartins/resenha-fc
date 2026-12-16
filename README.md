# Resenha FC

App web para quem joga **FIFA / EA FC** e **PES / eFootball** com os amigos. Tudo roda num único `index.html`, sem backend, com a base de jogadores de cada edição em `data/`.

## O que tem

- **Torneios do seu jeito**: pontos corridos, mata-mata, grupos + mata-mata (estilo Copa) ou liga + playoffs. Ida e volta, final em jogo único, disputa de 3º lugar, pontuação e critérios de desempate configuráveis. Sorteio de clubes por estrelas e liga, tabela, chaveamento com pênaltis, artilharia e texto pronto para o WhatsApp.
- **Draft com orçamento**: cada amigo recebe a mesma grana e contrata qualquer jogador da edição. Primeiro fecha os 11 titulares; o que sobrar vira reservas. Regras opcionais: turnos (serpente), leilão, jogador exclusivo, limite por clube, overall máximo e só uma liga. Os times viram um torneio com um clique.
- **Modo carreira**:
  - análise do elenco e carências;
  - mercado com sugestões realistas (reforços, promessas, barganhas, empréstimos), preço estimado e chance de o jogador aceitar;
  - busca livre por qualquer jogador ou clube, e cadastro de jogadores fora da base (regens);
  - escalação com banco, cobradores, capitão, ranking de formações, recomendações de troca e time de rodízio;
  - vendas com o elenco inteiro e sugestões de quem negociar;
  - regras de realismo por janela, registro de transferências e avanço de temporadas com evolução por idade.
- **Jogadores**: busca com filtros e comparação lado a lado.
- **Amigos**: ranking geral (títulos, aproveitamento, gols) e confronto direto.

## Edições disponíveis

| Jogo | Edições | Observação |
| --- | --- | --- |
| FIFA | 07 a 23 | FIFA 07–11: valor e salário estimados |
| EA FC | 24, 25, 26, 27 | FC 25: valor, salário e potencial estimados · FC 27: base parcial (~7.900 jogadores) |
| PES | 2019, 2020 | Notas e posições reais do PES (2019: ~8.600 jogadores; 2020: ~650 principais). O resto vem da base da mesma temporada |
| PES / eFootball | 2008–2018, 2021, eFootball 2022–2026 | Elencos reais da temporada, notas aproximadas pela base FIFA/FC equivalente e posições no padrão PES |

Não existe API oficial e gratuita da EA ou da Konami. As bases vêm de datasets públicos da comunidade (créditos abaixo).

## Rodar localmente

O app busca `data/*.json` com `fetch`, então precisa de um servidor (abrir o arquivo direto com `file://` não funciona):

```bash
python3 -m http.server 8000
# abra http://localhost:8000
```

Também funciona direto no **GitHub Pages** (Settings → Pages → branch `main`, pasta `/`).

**Onde os dados ficam salvos:** fora do Claude, torneios, drafts e carreiras ficam no `localStorage` do navegador. Publicado como artifact no Claude, o app sincroniza com a conta.

## Estrutura

```
index.html              app completo (HTML + CSS + JS)
data/<edição>.json      base de jogadores por edição (tabelas de ligas/clubes/nações + uma linha por jogador)
scripts/fetch_datasets.sh  baixa os datasets de origem
scripts/build_data.py   gera data/*.json a partir dos datasets
tests/e2e_test.py       teste de ponta a ponta com Playwright
```

Colunas de cada jogador em `data/*.json`: `id, nome, nome completo, posições, overall, potencial, idade, clube, nação, valor (mil €), salário (centenas de € por semana), fim do contrato, ritmo, finalização, passe, drible, defesa, físico, nota real do PES (1/0)`.

## Regerar as bases

```bash
pip install pandas numpy openpyxl
bash scripts/fetch_datasets.sh
python3 scripts/build_data.py
```

O script junta as notas reais do PES aos jogadores da mesma temporada por nome, nacionalidade, idade e altura. Também estima o valor e o salário que faltam pela mediana de jogadores com o mesmo overall e a mesma idade, e separa ligas com o mesmo nome em países diferentes, como "Serie A" e "Brasileirão Série A".

## Testes

```bash
pip install playwright && playwright install chromium
python3 tests/e2e_test.py
```

## Créditos dos dados

- FIFA 15 a EA FC 24: [BafanaCode/Advanced-Data-Analysis-and-Visualization-fc24-analysis](https://github.com/BafanaCode/Advanced-Data-Analysis-and-Visualization-fc24-analysis)
- FIFA 07 a 14: [Big-Data-FC/datasets](https://github.com/Big-Data-FC/datasets)
- EA FC 25: [BBBtp/FC25-players-dataset](https://github.com/BBBtp/FC25-players-dataset)
- EA FC 26: [ismailoksuz/EAFC26-DataHub](https://github.com/ismailoksuz/EAFC26-DataHub)
- EA FC 27: [mattabelhom/fc-27-players-dataset](https://github.com/mattabelhom/fc-27-players-dataset)
- PES 2019: [harshkava/PES-Player-analysis-using-Deep-learning](https://github.com/harshkava/PES-Player-analysis-using-Deep-learning)
- PES 2020: [g4seek/pes2020](https://github.com/g4seek/pes2020)

FIFA, EA SPORTS FC, PES e eFootball são marcas de seus respectivos donos. Este é um projeto de fã, sem vínculo com a EA ou a Konami.
