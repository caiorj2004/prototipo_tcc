# Contexto do Projeto: Protótipo Sistema de Inteligência para Agricultura Familiar (TCC)

## 1. Visão Geral e Objetivo
Este projeto é o protótipo de um Trabalho de Conclusão de Curso (TCC) na área de Ciência de Dados e Inteligência Artificial. O objetivo central é desenvolver um Sistema de Inteligência focado em estruturar, centralizar e visualizar informações socioeconômicas estratégicas para a agricultura familiar. 

## 2. Filosofia de Engenharia e Stack Tecnológico
A arquitetura do projeto segue uma abordagem "Python-first", evitando ferramentas tradicionais e engessadas de Business Intelligence.
*   **Frontend/UI:** Construído inteiramente em Python utilizando Dash e Plotly, consumindo componentes estilizados via Tailwind CSS.
*   **Manipulação de Dados:** O processamento de dados, transformações e agregações devem ser feitos estritamente utilizando `pandas`.
*   **Ingestão e Automação:** A alimentação dos dados será automatizada via scripts em Python, utilizando técnicas de web scraping (com `BeautifulSoup` ou similares) e consumo de APIs para buscar dados de mercado, preços agrícolas e regulamentações.
*   **Deploy:** A aplicação é conteinerizada via Docker para hospedagem no Hugging Face Spaces.

## 3. Integridade e Fidelidade de Dados
É uma diretriz absoluta do projeto: o sistema deve refletir apenas os dados reais coletados ou fornecidos. Em hipótese alguma o código deve inventar dados, preencher tabelas com valores aleatórios não solicitados ou gerar porcentagens fictícias. A fidelidade ao material fonte é crítica para a validade do TCC.

## 4. Evolução e Machine Learning (Roadmap)
O código deve ser modular. Atualmente, o projeto está na fase descritiva (visualização de dados e histórico), com os resultados da tipologia do TCC. No entanto, a arquitetura deve prever a futura integração de pipelines de Machine Learning. O escopo futuro inclui a aplicação de modelos preditivos e estatísticos — com preferência para Regressão Linear, dada sua interpretabilidade para dados socioeconômicos e correlações de variáveis — para prever tendências de preços e produtividade.

## 5. Dicionário de Dados e Fontes (Especificações de Extração)
O backend (ingestão e processamento Pandas) deve extrair dados de quatro fontes distintas para alimentar os placeholders do frontend. 

1. **Censo Agropecuário 2017:**
   * Distribuição e frequência de estabelecimentos por cor/raça.
   * Distribuição do valor de produção por cor/raça (Total/Média).
   * Quantidade produzida por cor/raça.

2. **IBGE PAM/PPM (2017 em diante):**
   * Ranking Top 10 Agricultura.
   * Ranking Top 10 Pecuária.

3. **CNPO (Cadastro Nacional de Produtores Orgânicos):**
   * Distribuição de atividades por cidade.
   * Frequência das principais atividades focado apenas no DF.
   * Escopos operacionais por cidade e principais escopos focados no DF.
   * Tipos de Entidade certificadora/produtora.
   * Relação de Entidades ativas.

4. **CAF (Cadastro Nacional da Agricultura Familiar):**
   * *Atenção:* Operar com arquivos de múltiplas abas; gerar um DataFrame isolado para cada aba relevante. **Filtrar exclusivamente para UF = DF.**
   * **Aba CARACTERIZACAO (Perfil):** Classificar por Assentado pelo PNRA, Beneficiário do PNCE, Quilombola/indígena/povos tradicionais, e demais agricultores.
   * **Aba ATIVIDADE (Atividade Principal):** Categorizar entre Agricultura/pecuária, aquicultura, silvicultura, extrativista, pescador artesanal.
   * **Aba RENDA (Distribuição de Renda):** Calcular Produção total, renda per-capita e a mediana dos valores dos produtos.
   * *Regra estrita:* Ignorar sumariamente qualquer aba não listada acima.

## 6. Páginas do TCC (versão final)
- `/tipologia` e `/pdad-rural` (`pages/tipologia.py`, `pages/pdad_rural.py`), alimentadas por `data_pipeline_tcc.py` a partir de `dados_tcc/*.csv` (agregados, no Git comum, fora do LFS). Fonte: `pdad_tipologia_cluster` v1.1.0 (DOI 10.5281/zenodo.24373560; versão 10.5281/zenodo.24950436).
- Abas de `/tipologia`: Mapa e grupos, Perfil dos grupos, Segmentos, Modelos, Estabilidade, Variação e espaço, Conectividade e pilotos, Apoio à produção (exploratória).
- Modelo principal: `M2_semEscadas_K3` (nunca chamar de "melhor"; M0/M1 comparação, M2b sensibilidade). A estrutura é fraca: bootstrap ARI 0,54 vs nulo 0,51 (p = 0,34) e nenhum K supera o nulo que preserva a covariância; só K = 2 é estável. É um gradiente de urbanização formal, não tipos naturais.
- Números de referência: 49 segmentos, 23 RAs, 5.075 domicílios (66.540 expandidos; segmentos cobrem 66.482), grupos A/B/C com 12/20/17 segmentos. Validação externa: só o CadÚnico é robusto.
- Territórios piloto do grupo Agrotec: Santa Maria, Gama e Paranoá.
- Rótulo de subpopulação exibido: "Moradia e Lazer" (a base chama "Características Urbanas").
- Associações, não causalidade. Os testes (`tests/test_smoke.py`) conferem esses números.

## 7. Protótipo do modelo bayesiano de incentivos (`/incentivos`)
- Página `pages/incentivos.py` (conteúdo em `pages/_incentivos_conteudo.py`), alimentada por `dados_tcc/bayes_*.csv` via `data_pipeline_tcc.bayes()`. Origem: notebook v3 (`P2_v3_Incentivos_Bayes.ipynb`, seção 16), continuação do trabalho final de Inferência Bayesiana (P2); cópia para o app com `tools/gerar_tabelas_bayes.py`.
- Status: **protótipo em revisão pela orientadora**. Não chamar de resultado final.
- Base: 3.316 domicílios próprios, 227 com incentivo (6,1% ponderado), 49 segmentos, 23 RAs. Etapa 2: 199 com programa conhecido (crédito 76, ATER 61, fomento 17, outro 45) e 28 "não sabe qual".
- Modelo exibido: **S1** (domicílio + segmento). O S1e (com escritórios da Emater) é sensibilidade. A P2 aparece só na aba "Evolução e validação" (não prevê RAs novas melhor que a taxa média).
- Leituras obrigatórias: associações, não causalidade; os escores da PCA do TCC não melhoram a previsão; crédito e ATER são independentes nos territórios; o tipo de programa não é previsível numa RA nova; a composição por programa só vale para as RAs da amostra.
