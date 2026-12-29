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


def _ler_sidra(data_dir):
    """Lê os Parquet longos gerados por coleta/ibge.py; devolve (agri, pec, ano_agri, ano_pec) ou None."""
    pa = os.path.join(data_dir, 'ibge_pam_valor_producao_DF.parquet')
    pp = os.path.join(data_dir, 'ibge_ppm_rebanhos_DF.parquet')
    if not (os.path.exists(pa) and os.path.exists(pp)):
        return None
    a, p = pd.read_parquet(pa), pd.read_parquet(pp)
    ano_a, ano_p = int(a['Ano'].max()), int(p['Ano'].max())
    a = a[(a['Ano'] == ano_a) & (~a['Produto'].isin(IGNORAR_PAM))].copy()
    a['Produto'] = a['Produto'].replace(ROTULO_PAM)
    a = a.groupby('Produto', as_index=False)['Valor'].sum().sort_values('Valor', ascending=False).reset_index(drop=True)
    p = p[(p['Ano'] == ano_p) & (p['Codigo'].isin(ROTULO_PPM))].copy()
    p['Produto'] = p['Codigo'].map(ROTULO_PPM)
    p = p[['Produto', 'Valor', 'Unidade']].sort_values('Valor', ascending=False).reset_index(drop=True)
    return a, p, ano_a, ano_p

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
    
    sidra = _ler_sidra(data_dir)
    if sidra is not None:
        a, p, ano_a, ano_p = sidra
        return {'agricultura': a, 'pecuaria': p, 'ano_agricultura': ano_a, 'ano_pecuaria': ano_p}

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
        'pecuaria': df_pec,
        'ano_agricultura': 2024,
        'ano_pecuaria': 2024
    }

if __name__ == "__main__":
    dados = load_data_2024()
    print("Agricultura:")
    print(dados['agricultura'].head())
    print("\nPecuária:")
    print(dados['pecuaria'].head())
