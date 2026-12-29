import pandas as pd
import os

from functools import lru_cache

# Rótulos exibidos (mantêm os do app); o SIDRA usa nomes como 'Soja (em grão)' e 'Batata-inglesa'.
ROTULO_PAM = {'Soja (em grão)': 'Soja', 'Milho (em grão)': 'Milho em grão', 'Feijão (em grão)': 'Feijão',
              'Arroz (em casca)': 'Arroz', 'Banana (cacho)': 'Banana', 'Batata-inglesa': 'Batata',
              'Café (em grão) Total': 'Café', 'Cevada (em grão)': 'Cevada', 'Ervilha (em grão)': 'Ervilha em grão',
              'Sorgo (em grão)': 'Sorgo', 'Trigo (em grão)': 'Trigo', 'Palmito': 'Palmito (cultivo)',
              'Abacaxi*': 'Abacaxi'}
IGNORAR_PAM = ('Total', 'Café (em grão) Arábica', 'Café (em grão) Canephora')
ROTULO_PPM = {'32796': 'Galináceos', '32794': 'Suínos (Porcos)', '2670': 'Bovinos (Bois e Vacas)',
              '2680': 'Codornas', '2672': 'Equinos (Cavalos)', '2677': 'Ovinos (Ovelhas e Carneiros)',
              '2681': 'Caprinos (Bodes e Cabras)', '2675': 'Bubalinos (Búfalos)'}


# A PAM 2025 mudou a lista de produtos: 14 entraram (códigos abaixo) e alguns saíram. Para eles não existe
# valor do outro lado de 2025, então variação e total "cheio" entre 2024 e 2025 não são comparáveis.
ANO_NOVA_LISTA_PAM = 2025
NOVOS_PAM = {str(c) for c in range(83388, 83402)}
RETIRADOS_PAM = {'40110'}  # Ervilha (em grão), o retirado que tinha valor no DF


def _ler_sidra(data_dir):
    """Lê os Parquet longos gerados por coleta/ibge.py; devolve (agricultura, pecuaria) com todos os anos, ou None."""
    pa = os.path.join(data_dir, 'ibge_pam_valor_producao_DF.parquet')
    pp = os.path.join(data_dir, 'ibge_ppm_rebanhos_DF.parquet')
    if not (os.path.exists(pa) and os.path.exists(pp)):
        return None
    a, p = pd.read_parquet(pa), pd.read_parquet(pp)
    a = a[~a['Produto'].isin(IGNORAR_PAM)].copy()
    a['Produto'] = a['Produto'].replace(ROTULO_PAM)
    p = p[p['Codigo'].isin(ROTULO_PPM)].copy()
    p['Produto'] = p['Codigo'].map(ROTULO_PPM)
    ordem = dict(by=['Ano', 'Valor'], ascending=[True, False], ignore_index=True)
    cols = ['Ano', 'Codigo', 'Produto', 'Valor', 'Unidade']
    return a[cols].sort_values(**ordem), p[cols].sort_values(**ordem)


@lru_cache(maxsize=1)
def load_serie_ibge():
    """{'agricultura', 'pecuaria'}: tabelas longas (Ano, Codigo, Produto, Valor, Unidade), 2017 em diante.
    Sem os arquivos da coleta automática, usa as planilhas de 2024 (um ano só)."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    sidra = _ler_sidra(os.path.join(base_dir, 'data'))
    if sidra is not None:
        return {'agricultura': sidra[0], 'pecuaria': sidra[1]}
    d = load_data_2024()
    return {k: d[k].assign(Ano=2024, Codigo='') for k in ('agricultura', 'pecuaria')}


def comparavel_pam(codigo, ano_a, ano_b):
    """False se o produto entrou ou saiu da PAM entre os dois anos."""
    cruza = min(ano_a, ano_b) < ANO_NOVA_LISTA_PAM <= max(ano_a, ano_b)
    return not (cruza and (codigo in NOVOS_PAM or codigo in RETIRADOS_PAM))


def total_comparavel_pam(df, ano_a, ano_b):
    """Totais da agricultura nos dois anos contando só os produtos pesquisados em ambos."""
    d = df[[comparavel_pam(c, ano_a, ano_b) for c in df['Codigo']]]
    return d.loc[d['Ano'] == ano_a, 'Valor'].sum(), d.loc[d['Ano'] == ano_b, 'Valor'].sum()

def clean_valor_pecuaria(x):
    if pd.isna(x):
        return x
    # Fix for thousands parsed as decimals (e.g. 160.664 -> 160664)
    if x < 1000 and (x % 1 != 0):
        return int(round(x * 1000))
    return int(x)

@lru_cache(maxsize=1)
def load_data_2024():
    """
    Carrega e limpa os dados de Agricultura e Pecuária de 2024 em Parquet ou Excel.
    Retorna um dicionário com os DataFrames prontos para uso.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, 'data')
    
    file_agri_pq = os.path.join(data_dir, 'Agricultura_Valor_producao_2024.parquet')
    file_agri_xl = os.path.join(data_dir, 'Agricultura - Valor da produção (2024).xlsx')
    
    file_pec_pq = os.path.join(data_dir, 'Pecuaria_Rebanhos_2024.parquet')
    file_pec_xl = os.path.join(data_dir, 'Pecuária - Rebanhos (2024).xlsx')
    
    try:
        if os.path.exists(file_agri_pq):
            df_agri = pd.read_parquet(file_agri_pq)
        else:
            df_agri = pd.read_excel(file_agri_xl)
        if 'Valor' in df_agri.columns:
            df_agri = df_agri.sort_values(by='Valor', ascending=False).reset_index(drop=True)
    except Exception as e:
        print(f"Erro ao ler agricultura 2024: {e}")
        df_agri = pd.DataFrame(columns=['Produto', 'Valor'])
        
    try:
        if os.path.exists(file_pec_pq):
            df_pec = pd.read_parquet(file_pec_pq)
        else:
            df_pec = pd.read_excel(file_pec_xl)
        if 'Valor' in df_pec.columns:
            df_pec['Valor'] = df_pec['Valor'].apply(clean_valor_pecuaria)
    except Exception as e:
        print(f"Erro ao ler pecuária 2024: {e}")
        df_pec = pd.DataFrame(columns=['Produto', 'Valor', 'Unidade'])
        
    return {
        'agricultura': df_agri,
        'pecuaria': df_pec
    }

if __name__ == "__main__":
    for nome, df in load_serie_ibge().items():
        print(nome, sorted(df['Ano'].unique()))
        print(df[df['Ano'] == df['Ano'].max()].head())
