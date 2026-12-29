# Coleta automática de dados

Workflow `.github/workflows/atualizar-dados.yml` (toda segunda, 06:17 UTC, ou manual em *Actions → Atualizar dados → Run workflow*):

1. baixa a base atual do dataset HF (`caiorj2004/agrotec-dados`; na 1ª vez semeia com `data/*.parquet`);
2. roda `python -m coleta.atualizar` — fontes isoladas (uma falha não derruba as outras);
3. publica no dataset e reinicia o Space **só se algo mudou** (sem rebuild de imagem);
4. o app lê o dataset na inicialização (`data_store.sincronizar()`), com fallback para `data/`.

| Fonte | Origem | Frequência | Observação |
|---|---|---|---|
| CNPO | MAPA (`cnpo-mapa-DD-MM-AAAA.xlsx`) | mensal | meses faltantes são buscados no "Histórico do CNPO por ano" (zips semestrais). Colunas pessoais (nome, CPF/CNPJ, contato) são descartadas. |
| CAF | MDA/transparência | mensal (RENDA semestral) | mês de referência = mês anterior à data de extração; layout anterior a ago/2025 é ignorado. |
| MCDR | BCB Olinda SICOR | mensal | valores antigos podem ser revisados pelo BCB; 2026 é ano parcial. |
| IBGE PAM/PPM | SIDRA 5457 / 3939 | anual | app mostra o ano mais recente. |

Rodar localmente: `python -m coleta.atualizar --destino staging [--fonte cnpo caf mcdr ibge] [--cnpo-arquivos a.xlsx ...]`.

Configuração manual (feita pelo dono): criar o dataset `caiorj2004/agrotec-dados` e o secret `HF_TOKEN` (token com escrita) no GitHub. Variável opcional `AGROTEC_DATASET`; no Space, `AGROTEC_DATASET=off` desativa a sincronização. Fora do Space o app usa `data/` do repositório; para usar os dados atualizados localmente, defina `AGROTEC_DATASET=caiorj2004/agrotec-dados`.
