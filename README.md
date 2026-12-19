# sp-seguranca-mobilidade

Estimativa do **nível de ocorrências criminais por hora em cada estação do Metrô de São Paulo**, a partir de boletins de ocorrência da SSP-SP, do fluxo de passageiros do Metrô e da população dos distritos.

Projeto integrador de Ciência de Dados. Período analisado: 01/01/2026 a 31/10/2026, capital paulista, dias úteis.

> **Leitura correta dos resultados.** Boletins de ocorrência medem registros policiais, não risco nem todos os crimes. O projeto mostra associações entre registros, hora, fluxo e população; não prova causa.

---

## Pergunta

Quantas ocorrências devemos esperar, por hora, perto de cada estação do Metrô em um dia útil, dado o fluxo da estação e a população do distrito? Quais estações e horas fogem desse esperado?

## Principais resultados

Dados jan–out/2026: 359.282 boletins da capital (após remover registros administrativos), 314.450 com coordenada válida. A análise por estação usa os registros com coordenada e hora até 300 m de uma das 62 estações (linhas 1, 2, 3 e 15) em 217 dias úteis, em duas versões da contagem: todas as coordenadas e sem coordenadas repetidas 50 vezes ou mais ("sem_rep").

| | Todas | Sem repetidas |
|---|---|---|
| Efeito de dobrar o fluxo da estação | +45% | +24% |
| Efeito de dobrar a população do distrito | −25% | −29% |
| MAE na validação cruzada (por estação) | 5,51 | 3,77 |
| Spearman do total por estação (estações fora do ajuste) | 0,83 | 0,68 |

- **Modelo escolhido:** M2, binomial negativo com efeito da hora, ln(fluxo) e ln(população do distrito) e exposição ln(dias úteis).
- **Perfil horário:** pico entre 18 h e 20 h nas duas versões. O pico da manhã (7–8 h) depende de coordenadas repetidas.
- **Estações acima do esperado nas duas versões:** República, Anhangabaú, Santana, Vila Mariana. **Abaixo:** Jardim Colonial, Clínicas, Guilhermina-Esperança, Vila Prudente, Belém, Tiradentes. Luz, Sé e algumas outras dependem do tratamento das coordenadas repetidas.
- **Teste temporal** (treino em jan–ago, teste em set–out): o M2 supera M0 e M1, mas não a simples repetição do histórico da própria estação. O modelo explica o nível geral e serve para estações sem histórico; não prevê com precisão cada estação.
- **Nível de distrito**: população (0,35), fluxo (0,15) e área (−0,26) associam-se ao total de roubos e furtos; correlação fora da amostra de 0,49.

Os números completos estão nas tabelas de `data/aggregated/`.

## Estrutura do repositório

```
sp-seguranca-mobilidade/
├── README.md
├── environment-notebooks.yml        # ambiente conda dos notebooks
├── requirements.txt
├── src/
│   └── app.py                       # painel Streamlit
├── notebooks/
│   ├── 01_setup.ipynb
│   ├── 02_coleta.ipynb
│   ├── 03_coordenadas_metro.ipynb
│   ├── 04_coleta_ssp.ipynb
│   ├── 05_cruzamento_espacial.ipynb
│   ├── 06_tabela_modelagem.ipynb
│   ├── 07_modelo_contagem.ipynb
│   ├── 08_estacao_hora.ipynb
│   ├── 09_modelo_estacao_hora.ipynb
│   └── 10_teste_temporal.ipynb
├── data/
│   ├── raw/                         # dados baixados (não versionados)
│   ├── processed/                   # saídas dos notebooks 02–04
│   └── aggregated/                  # tabelas finais (saídas dos notebooks 05–10)
```

## Dados de entrada

Os dados brutos não estão no repositório por tamanho e origem. Baixe-os e coloque-os nas pastas indicadas.

| Dado | Fonte | Pasta |
|---|---|---|
| Boletins de ocorrência (planilha `SPDadosCriminais_2026`) | SSP-SP, dados abertos | `data/raw/ssp-sp/` |
| Demanda de passageiros por estação, média de dias úteis, 2026 | Metrô de São Paulo, dados abertos | `data/raw/metro/` |
| População por distrito, Censo 2022 (tabela 314-02) | Prefeitura de São Paulo (SMUL/GEOINFO) | `data/raw/censo/` |
| Limites dos distritos (`distrito_municipal_v2.shp`) | Prefeitura de São Paulo (GeoSampa) | `data/raw/distritos/` |
| Posição das estações e limite do município | OpenStreetMap, via `osmnx` |
| GTFS da SPTrans (`stops.txt`, `routes.txt`) | SPTrans | `data/raw/_sptrans_gtfs/` |

O GTFS da SPTrans só é usado na parte exploratória sobre ônibus do notebook 05, que não entra no modelo nem no artigo.

**Do xlsx da SSP para o CSV do notebook 04.** O notebook 04 lê `data/raw/ssp-sp/ssp_2026_colunas_selecionadas.csv`, com 11 colunas, nesta ordem:

`DATA_OCORRENCIA_BO, HORA_OCORRENCIA_BO, DESC_PERIODO, DESCR_TIPOLOCAL, DESCR_SUBTIPOLOCAL, BAIRRO, LATITUDE, LONGITUDE, NOME_MUNICIPIO_CIRCUNSCRICAO, RUBRICA, NATUREZA_APURADA`

Ao gerar o CSV a partir do xlsx, converta as datas do Excel para `AAAA-MM-DD`, a hora para `HH:MM:SS` (vazia se ausente) e troque o texto `NULL` por vazio. O xlsx traz duas abas de dados (`JAN-JUN_2026` e `JUL-DEZ_2026`). Confira se a última linha de `MES_ESTATISTICA` corresponde ao mês esperado: arquivos antigos podem parar em agosto.

## Ambiente

Windows, conda, ambiente `sp-mobilidade`, criado a partir do arquivo `environment-notebooks.yml`:

```bash
conda env create -f environment-notebooks.yml
conda activate sp-mobilidade
jupyter lab
```

O painel (`src/app.py`) só precisa do `requirements.txt` (streamlit, pandas, folium, numpy) e dos arquivos de `data/aggregated/`. Por isso o arquivo conda não se chama `environment.yml`: o Streamlit Cloud daria prioridade a ele e tentaria instalar pacotes que o painel não usa.


```bash
streamlit run src/app.py
```

Os notebooks usam caminhos relativos (`../data/...`); abra-os a partir da pasta `notebooks/`.

## Pipeline

Rode na ordem. Cada notebook lê o que o anterior gravou.

| # | Notebook | O que faz | Saídas principais |
|---|---|---|---|
| 01 | `01_setup` | Verifica as versões das bibliotecas (pandas, geopandas, shapely, folium, plotly) | – |
| 02 | `02_coleta` | Lê a demanda do Metrô; soma entradas e transferências por estação (média de dia útil) | `processed/metro_fluxo_estacao.csv` |
| 03 | `03_coordenadas_metro` | Busca no OpenStreetMap (osmnx) a posição das estações e junta com a tabela de fluxo pelo nome | `processed/metro_estacoes_coord.csv` |
| 04 | `04_coleta_ssp` | Filtra a capital, remove registros administrativos, classifica por categoria (Roubo, Furto etc.), valida coordenadas e define turno | `processed/ssp_2026_tratado.csv` |
| 05 | `05_cruzamento_espacial` | Cruzamento espacial: ocorrências × estações (300 m) e × distritos; coordenadas repetidas (`rep50`) | `aggregated/metro_ocorrencias.csv`, `distritos.csv`, `distritos.geojson` |
| 06 | `06_tabela_modelagem` | Junta população (Censo 2022), área, fluxo do Metrô e contagens por distrito | `aggregated/tabela_modelagem.csv` |
| 07 | `07_modelo_contagem` | Modelo binomial negativo por distrito (contexto): esperado × observado e validação cruzada | `aggregated/modelo_contagem_residuos.csv`, `cv_contagem.csv` |
| 08 | `08_estacao_hora` | Tabela estação × hora (62 × 24) em dias úteis, com versões `todas` e `sem_rep` e diagnósticos de qualidade (hora ausente, coordenadas repetidas) | `aggregated/estacao_hora.csv` |
| 09 | `09_modelo_estacao_hora` | Modelo principal M2 e comparação M0–M3 com validação cruzada por estação | `aggregated/modelo_estacao_hora.csv`, `comparacao_estacao_hora.csv` |
| 10 | `10_teste_temporal` | Treino em jan–ago e teste em set–out; compara M0, M1, M2 e duas linhas de base de persistência | `aggregated/teste_temporal.csv`, `teste_temporal_celulas.csv` |

### Rodando as duas versões

Os notebooks 09 e 10 têm um parâmetro de versão e sobrescrevem o mesmo arquivo a cada execução. Rode cada versão e renomeie as saídas (o painel procura estes nomes):

| Notebook | Parâmetro | Renomear a saída para |
|---|---|---|
| 09 | `Y = "n_todas"` | `modelo_estacao_hora_todas.csv` |
| 09 | `Y = "n_sem_rep"` | `modelo_estacao_hora_sem_rep.csv` |
| 10 | `VERSAO = "todas"` | `teste_temporal_todas.csv` |
| 10 | `VERSAO = "sem_rep"` | `teste_temporal_sem_rep.csv` |

Os arquivos `comparacao_estacao_hora.csv` (notebook 09) e `teste_temporal_celulas.csv` (notebook 10) também são sobrescritos a cada execução; nenhum notebook nem o painel os lê, então renomeie-os só se quiser guardar as duas versões (por exemplo, com os sufixos `_todas` e `_sem_rep`). O `estacao_hora.csv` do notebook 08 já traz as duas versões (`n_todas` e `n_sem_rep`) e não precisa de renomeação.

Os parâmetros `FILTRO` (08 e 10) permitem restringir a contagem, por exemplo a roubo e furto. O parâmetro `DATA_CORTE` do notebook 10 define o início do teste e `DATA_FIM` corta um último mês incompleto.

### Atualizando com dados novos

1. Gere o novo `ssp_2026_colunas_selecionadas.csv` e substitua o de `data/raw/ssp-sp/`.
2. Guarde cópias das pastas `data/processed` e `data/aggregated` antes de sobrescrever.
3. Rode 04 → 05 → 06 → 07 → 08 → 09 → 10.
4. O notebook 06 precisa rodar depois do 05, e o 07 depois do 06; se não, o modelo por distrito usa contagens desatualizadas.
5. Ajuste `DATA_CORTE` no 10 e confira, na tabela mensal do notebook, se o último mês está completo.

## Método em resumo

- Atribuição espacial: cada ocorrência com coordenada e hora válidas vai para a estação mais próxima, desde que a até 300 m (EPSG:31983). Só dias úteis.
- Unidade de análise: estação × hora (1.488 células).
- Modelo M2: binomial negativo (NB2), `ln μ(s,h) = ln(dias úteis) + β_h + β1·ln(fluxo) + β2·ln(população do distrito)`. O fluxo é a média diária de dia útil, uma por estação; o formato horário vem do efeito da hora, comum a todas as estações. Não há fluxo por hora nos dados públicos.
- Comparação: M0 (hora), M1 (+ fluxo), M2 (+ população), M3 (+ fluxo × hora). Validação cruzada em 5 partes por estação (`GroupKFold`), com MAE e correlação de Spearman por célula e por estação; erros-padrão agrupados por estação.
- Robustez: duas versões da contagem (todas × sem coordenadas repetidas ≥ 50 vezes).
- Teste temporal: treino jan–ago, teste set–out. Linhas de base: "repete o treino (estação × hora)" e "repete o treino (estação)".

## Painel

```bash
cd src
streamlit run app.py
```

Abas: Estação × hora (perfil por estação, mapa por hora, ranking), Estações do Metrô, Distritos e Sobre o modelo e limites. O painel lê os arquivos de `data/aggregated/` descritos acima.

## Limitações

- Fluxo diário, não horário, e só para as linhas 1, 2, 3 e 15; linhas privadas e CPTM ficaram de fora.
- Cerca de 36% dos boletins não têm hora e 12% não têm coordenada válida; a composição muda de mês para mês (coordenada de 81% para 92% e hora de 68% para 61% entre janeiro e outubro).
- Coordenadas repetidas (≥ 50 vezes) concentram-se perto das estações e alteram o efeito do fluxo e a posição de estações como Luz e Sé.
- Os meses mais recentes podem estar incompletos por registros tardios.
- O raio de 300 m inclui o entorno da estação (por exemplo, República de madrugada, com o Metrô fechado).
- Só dias úteis; feriados em dia de semana não foram descontados.
- O teste temporal cobre apenas dois meses.
- O fluxo de Luz e República aparece com o mesmo valor (122 mil) na tabela de demanda usada.

## Próximos passos

- Obter o fluxo das linhas privadas e da CPTM junto às concessionárias e, se possível, o fluxo por faixa horária.
- Rodar a análise só com roubo e furto.
- Testar modelos mais flexíveis e incluir efeito aleatório por estação.
- Incluir fins de semana com fluxo próprio.

## Referências

- Cameron, A. C.; Trivedi, P. K. (2013). *Regression Analysis of Count Data*. 2. ed. Cambridge University Press.
- Ceccato, V.; Moreira, G. C. (2021). The dynamics of thefts and robberies in São Paulo's Metro, Brazil. *European Journal on Criminal Policy and Research*, 27(3), 353–373.
- Cohen, L. E.; Felson, M. (1979). Social change and crime rate trends: a routine activity approach. *American Sociological Review*, 44(4), 588–608.
- Irvin-Erickson, Y.; La Vigne, N. (2015). A spatio-temporal analysis of crime at Washington, DC metro rail: stations' crime-generating and crime-attracting characteristics as transportation nodes and places. *Crime Science*, 4(14).
- Li, N.; Kim, Y.-A. (2023). Subway station and neighborhood crime: an egohood analysis using subway ridership and crime data in New York City. *Crime & Delinquency*, 69(11), 2303–2328.
- Moreira, G. C.; Ceccato, V. (2021). Testing theft transmission in and around São Paulo metro stations, Brazil. *Journal of Transport Geography*, 94.
