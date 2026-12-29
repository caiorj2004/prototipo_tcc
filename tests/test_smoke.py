"""Teste de fumaça: todas as páginas respondem e as abas/filtros das páginas do TCC geram figuras.
Rodar: pytest -q   (ou python tests/test_smoke.py)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import app, server  # noqa: E402
import subprocess, os, tempfile

ROTAS = ['/', '/ibge', '/cnpo', '/caf', '/credito-rural', '/tipologia', '/pdad-rural', '/incentivos']

def test_rotas():
    c = server.test_client()
    for r in ROTAS:
        assert c.get(r).status_code == 200, r

def test_sem_dados_tcc():
    """Sem dados_tcc/ o app sobe e as páginas do TCC mostram aviso (não derrubam o app)."""
    vazio = tempfile.mkdtemp()
    cod = ("import sys; sys.path.insert(0, %r); from app import server; c = server.test_client();"
           "r = [c.get(p).status_code for p in ('/', '/tipologia', '/pdad-rural', '/incentivos')]; assert r == [200, 200, 200, 200], r; print('ok')") % str(Path(__file__).resolve().parent.parent)
    out = subprocess.run([sys.executable, '-c', cod], env={**os.environ, 'DADOS_TCC_DIR': vazio}, capture_output=True, text=True)
    assert out.returncode == 0 and 'ok' in out.stdout, out.stderr[-500:]

def test_callbacks_tcc():
    from pages import _tipologia_conteudo as tipologia, _pdad_rural_conteudo as pdad_rural
    for v in ('mapa', 'perfil', 'seg', 'modelos', 'estab'):
        assert tipologia.troca_aba(v) is not None
    g, t = tipologia.atualiza_seg(['A'], None)
    assert g is not None and t is not None
    for v in ('perfil', 'renda', 'sub', 'corr'):
        assert pdad_rural.troca(v) is not None

def test_numeros_tcc():
    from data_pipeline_tcc import tipologia as T
    t = T()
    assert len(t['segmentos']) == 49
    assert t['grupos'].n_seg.tolist() == [12, 20, 17]
    assert int(t['totais'].iloc[0].amostra) == 5067
    assert int(t['totais'].iloc[0].dom) == 66482

def test_tabelas_tcc_final():
    """Valores das tabelas da versão final do TCC (Tab. 9, 19 e Moran/join count)."""
    from data_pipeline_tcc import tipologia_final
    F = tipologia_final()
    assert F, 'CSVs da versão final ausentes'
    v = F['variancia'].set_index('indicador')
    assert v.loc['Água da rede', ['ra', 'subpop', 'segmento', 'dentro']].tolist() == [18.1, 2.1, 32.3, 67.7]
    j = F['joincount'].iloc[0]
    assert (int(j.vinculos_mesmo_grupo), round(float(j.esperado_nulo), 1), round(float(j.p_perm), 3)) == (19, 13.6, 0.046)
    m = F['moran'].query("variavel == 'Infraestrutura pública (D3 PC1)' and vizinhanca == 'Queen'").iloc[0]
    assert (round(m.I, 2), round(m.p, 3)) == (0.34, 0.005)
    a = F['apoio_grupo']
    inc = a[a['var'] == 'incentivo'].set_index('grupo').p.round(1)
    assert inc.to_dict() == {'A': 2.9, 'B': 6.2, 'C': 6.3, 'Total': 5.5}
    af = F['af_componentes']
    assert len(af) == 12 and set(af.grupo) == {'A', 'B', 'C'}

def test_abas_tipologia_final():
    from pages import _tipologia_conteudo as c
    for f in (c.secao_variacao, c.secao_pilotos, c.secao_apoio):
        assert len(f()) >= 3

def test_export_mcdr_top15_sao_as_maiores():
    """O CSV de instituições financeiras deve trazer as 15 MAIORES, como o gráfico."""
    import pandas as pd
    import app  # noqa: F401  (registra as páginas)
    from pages import mcdr
    dff = mcdr.get_filtered_mcdr('ALL')
    esperado = (dff.groupby('NOMEIF')['VALORTOTAL'].sum().sort_values(ascending=False).head(15))
    out = mcdr.download_mcdr_if(1, 'ALL')
    import io
    df = pd.read_csv(io.StringIO(out['content']))
    assert set(df['Instituição Financeira']) == set(esperado.index)
    assert df['Valor Total (R$)'].min() >= esperado.min() - 1e-6

def test_export_caf_percapita_difere_do_total():
    """O CSV per capita é agregado (média) e não repete os dados brutos do total."""
    import pandas as pd
    import app  # noqa: F401
    from pages import caf
    for chave in ('renda_valor', 'renda_qtd'):
        df = caf.dados_caf.get(chave, pd.DataFrame())
        if df.empty:
            continue
        tot, prod, col_t = caf.agrega_renda(df, 'total')
        per, _, col_p = caf.agrega_renda(df, 'percapita')
        assert tot is not None and per is not None
        assert col_t != col_p
        assert tot[prod].is_unique and per[prod].is_unique  # uma linha por produto

def test_cnpo_posicao_mensal_nao_e_somada():
    """O CNPO é um cadastro mensal (108 posições): 'Mais recente' devolve UMA posição, não 29 mil linhas."""
    import app  # noqa: F401
    from pages import cnpo
    d = cnpo.get_filtered_cnpo('ALL', 'ALL', 'ALL')
    assert len(set(zip(d['ANO_REFERÊNCIA'], d['MÊS_REFERÊNCIA']))) == 1
    df = cnpo.df_cnpo
    ult = df[(df['ANO_REFERÊNCIA'] == d['ANO_REFERÊNCIA'].iloc[0]) & (df['MÊS_REFERÊNCIA'] == d['MÊS_REFERÊNCIA'].iloc[0])]
    assert len(d) == len(ult) < len(df) / 20
    assert 'Certificadora' not in set(df['TIPO DE ENTIDADE'])  # caixa padronizada
def test_caf_posicao_mensal_nao_e_somada():
    """O CAF é um estoque mensal: 'Mais recente' devolve UMA posição, nunca a soma dos meses."""
    import app  # noqa: F401
    from pages import caf
    for chave in ('pf', 'genero', 'caracterizacao', 'renda_valor', 'renda_qtd'):
        df = caf.dados_caf[chave]
        f = caf.filter_df(df, 'ALL', 'ALL')
        assert len(set(zip(f['ANO'], f['MES']))) == 1, chave
    pf = caf.filter_df(caf.dados_caf['pf'], 'ALL', 'ALL')
    ultimo = caf.dados_caf['pf'].sort_values(['ANO', 'MES'], key=lambda c: c.astype(int)).iloc[-1]
    assert int(pf['TOTAL'].iloc[0]) == int(ultimo['TOTAL'])

def test_caf_donut_pf_pj_usa_so_contagens():
    """Antes o donut somava o código IBGE nos dois lados e mostrava 50% x 50%."""
    import app  # noqa: F401
    from pages import caf
    pie = caf.update_gerais('ALL', 'ALL')[0].data[0]
    pf, pj = pie.values
    tot_pf = int(caf.filter_df(caf.dados_caf['pf'], 'ALL', 'ALL')['TOTAL'].sum())
    tot_pj = int(caf.filter_df(caf.dados_caf['pj_area'], 'ALL', 'ALL')['CAFS'].sum())
    assert (pf, pj) == (tot_pf, tot_pj) and pf > 10 * pj

def test_caf_renda_por_ufpa_bate_com_a_base():
    """Produção por UFPA = total / UFPAs com produção (o valor que a própria base publica)."""
    import app  # noqa: F401
    from pages import caf
    for chave in ('renda_valor', 'renda_qtd'):
        df = caf.filter_df(caf.dados_caf[chave], 'ALL', 'ALL')
        per, prod, col = caf.agrega_renda(df, 'percapita')
        base = df.set_index('PRODUTO')['PRODUÇÃO PER-CAPTA (R$)']
        assert (per.set_index(prod)[col] - base).abs().max() < 1e-6

if __name__ == '__main__':
    test_rotas(); test_callbacks_tcc(); test_numeros_tcc(); test_export_mcdr_top15_sao_as_maiores(); test_export_caf_percapita_difere_do_total(); test_caf_posicao_mensal_nao_e_somada(); test_caf_donut_pf_pj_usa_so_contagens(); test_caf_renda_por_ufpa_bate_com_a_base(); test_cnpo_posicao_mensal_nao_e_somada(); print('ok')


def test_incentivos_bayes():
    """Protótipo do modelo bayesiano: tabelas, números de referência e abas."""
    from data_pipeline_tcc import bayes
    b = bayes()
    assert b, 'CSVs bayes_*.csv ausentes'
    t = b['totais'].iloc[0]
    assert (int(t.domicilios), int(t.eventos), int(t.segmentos), int(t.ras)) == (3316, 227, 49, 23)
    assert (int(t.credito), int(t.ater), int(t.fomento), int(t.outro), int(t.desconhecidos)) == (76, 61, 17, 45, 28)
    assert len(b['ra']) == 23 and len(b['segmentos']) == 49
    assert b['ra'][['p_inf', 'p_algum', 'p_sup']].apply(lambda r: r.p_inf <= r.p_algum <= r.p_sup, axis=1).all()
    comp = b['ra'][['comp_credito', 'comp_ater', 'comp_fomento', 'comp_outro']].sum(axis=1)
    assert ((comp - 1).abs() < 1e-3).all()
    v = b['validacao'].set_index('modelo')
    assert v.loc['S1', 'cv_auc'] > v.loc['S0', 'cv_auc'] and v.loc['S1', 'cv_delta_p2'] > 0
    from pages import _incentivos_conteudo as c
    for aba in c.SECOES:
        assert c.troca_aba(aba) is not None
    assert c.filtra_seg(['Gama'], None) is not None


def test_tailwind_carrega_antes_da_configuracao_do_tema():
    import app as m
    html = m.server.test_client().get('/').get_data(as_text=True)
    assert html.count('cdn.tailwindcss.com') == 1
    assert html.index('cdn.tailwindcss.com') < html.index('tailwind.config =')


def test_censo_matas_sem_categoria_repetida():
    from data_pipeline_censo import load_censo_data
    d = next(v for v in _tabelas(load_censo_data()) if 'Tipos de matas ou florestas' in v.columns)
    valores = dict(zip(d.iloc[:, 0], d.iloc[:, 1]))
    assert len(valores) == 3 and valores['Matas e/ou florestas naturais'] == 5961


def _tabelas(o):
    import pandas as pd
    if isinstance(o, pd.DataFrame):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _tabelas(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from _tabelas(v)


def test_censo_mao_de_obra_familiar_por_sexo():
    """SIDRA 6884, DF 2017: 8.242 homens e 3.540 mulheres com parentesco com o produtor."""
    import app  # noqa: F401
    from pages import censo
    total = censo.df_mo_com.set_index('Idade').loc['Total']
    assert total[[c for c in total.index if 'masculino' in c][0]] == 8242
    assert total[[c for c in total.index if 'feminino' in c][0]] == 3540
    assert {t.name: max(t.y) for t in censo.fig_mo_com.data} == {'Homens': 8242, 'Mulheres': 3540}


def test_censo_valor_omitido_nao_vira_zero():
    """'X' do IBGE (sigilo) aparece como omitido, e não como produção zero."""
    import app  # noqa: F401
    from pages import censo
    *_, tabela, fig = censo.update_censo_dashboard('Horticultura', 'Abobrinha')
    assert 'omitido pelo IBGE' in str(tabela)
    assert any('omitido' in a.text for a in fig.layout.annotations)
    assert fig.data[0].y[2] == 31272.76  # média (tabela 01927), não o total


def test_censo_opcoes_e_financiamento():
    import app  # noqa: F401
    from pages import censo
    for ramo in censo.ramos:
        opcoes, padrao = censo.update_produtos(ramo)
        assert 'Não aplicável' not in [o['value'] for o in opcoes]
        censo.update_censo_dashboard(ramo, padrao)
    assert censo.df_fin_gov.iloc[:, 1].sum() == censo.df_fin_obt.set_index(censo.df_fin_obt.columns[0]).loc['Sim'].iloc[0] == 663
