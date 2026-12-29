"""Página do IBGE: comparação entre anos e mudança da lista de produtos da PAM em 2025."""
import pandas as pd

import data_pipeline_2024 as dp


def _df():
    return pd.DataFrame([(2024, '40124', 'Soja', 100.0), (2025, '40124', 'Soja', 110.0),
                         (2024, '40110', 'Ervilha em grão', 10.0), (2025, '83396', 'Morango', 50.0)],
                        columns=['Ano', 'Codigo', 'Produto', 'Valor'])


def test_total_comparavel_ignora_produtos_que_entraram_ou_sairam():
    assert dp.total_comparavel_pam(_df(), 2025, 2024) == (110.0, 100.0)


def test_comparavel_so_restringe_ao_cruzar_2025():
    assert not dp.comparavel_pam('83396', 2025, 2024)
    assert dp.comparavel_pam('40110', 2024, 2023)
    assert dp.comparavel_pam('83396', 2026, 2025)
    assert dp.comparavel_pam('40124', 2025, 2024)


def test_callbacks_sem_dados_da_coleta():
    """Com as planilhas antigas (só 2024) a página continua funcionando."""
    import app  # noqa: F401
    import dash
    mod = __import__('sys').modules[next(p['module'] for p in dash.page_registry.values() if p['path'] == '/ibge')]
    ano = mod.ANO
    for comp in ('NENHUM', ano, mod.ANOS[-1]):
        assert len(mod.atualizar_ranking(ano, comp)) == 3
    mod.atualizar_linha_agri(None)
    mod.atualizar_linha_pec(mod.PADRAO_PEC)
