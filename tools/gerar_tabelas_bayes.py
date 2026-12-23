# Copia para dados_tcc/ as tabelas do protótipo do modelo bayesiano de incentivos (página /incentivos).
# Origem: notebook v3 "P2_v3_Incentivos_Bayes.ipynb" (projeto TCC/Agrotech), seção 16, que grava export_app/bayes_*.csv.
# O notebook usa o repositório do TCC (pdad_tipologia_cluster v1.1.0) e PyMC; só agregados por RA, segmento e coeficientes saem dele.
# Uso: python tools/gerar_tabelas_bayes.py CAMINHO/export_app
import sys, shutil
from pathlib import Path
import pandas as pd

ORIG = Path(sys.argv[1] if len(sys.argv) > 1 else 'export_app')
DEST = Path(__file__).resolve().parent.parent / 'dados_tcc'
ESPERADO = {'ra': ['ra', 'n_amostra', 'p_algum', 'p_inf', 'p_sup', 'comp_credito', 'comp_ater', 'escritorios_emater', 'amostra_pequena'],
            'segmentos': ['segmento', 'ra', 'subpopulacao', 'grupo', 'p_algum', 'p_inf', 'p_sup'],
            'coef_etapa1': ['variavel', 'rotulo', 'v3_media', 'v3_inf', 'v3_sup', 'p2_media'],
            'coef_etapa2': ['variavel', 'rotulo', 'programa', 'media', 'inf', 'sup', 'p_pos'],
            'validacao': ['modelo', 'auc_loo', 'cv_auc', 'cv_prauc', 'cv_delta_p2', 'cv_prev_obs', 'descricao'],
            'territorio_programas': ['tipo', 'item', 'media', 'inf', 'sup'],
            'perfis': ['perfil', 'modelo', 'p_algum'],
            'totais': ['domicilios', 'eventos', 'taxa_ponderada', 'credito', 'ater', 'fomento', 'outro']}
for k, cols in ESPERADO.items():
    f = ORIG / f'bayes_{k}.csv'
    falta = set(cols) - set(pd.read_csv(f).columns)
    assert not falta, f'{f.name}: faltam colunas {falta}'
    shutil.copy(f, DEST / f.name)
    print('copiado', f.name)
