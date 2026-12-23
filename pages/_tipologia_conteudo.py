import dash
import re
import numpy as np, pandas as pd
import plotly.graph_objects as go
from dash import html, dcc, Input, Output, callback
from data_pipeline_tcc import tipologia, tipologia_final, COR_GRUPO, COR_NEUTRA, ROTULO_VAR
from pages._comum import cabecalho, cartao, kpi, aviso, grafico, tabela, rodape_fonte


T = tipologia()
G = T['grupos'].set_index('grupo')
NOME = {g: f"{g} · {G.loc[g, 'nome']}" for g in G.index}
PERFIL = T['perfil_grupos']
SEG = T['segmentos']
tot = T['totais'].iloc[0]
F = tipologia_final()
DOI = 'https://doi.org/10.5281/zenodo.24373560'
_v = lambda x, d=1: f"{x:.{d}f}".replace('.', ',')

# ---------------- mapa
def _poligonos(caminho):
    """Converte um caminho SVG (M/L/Z) em listas x, y; subcaminhos separados por None."""
    xs, ys = [], []
    for sub in re.split(r'(?=M)', caminho):
        pts = re.findall(r'(-?\d+\.?\d*),(-?\d+\.?\d*)', sub)
        if len(pts) < 3: continue
        px = [float(x) for x, _ in pts]; py = [float(y) for _, y in pts]
        xs += px + [px[0], None]; ys += py + [py[0], None]
    return xs, ys

def fig_mapa():
    W, H = T['mapa_dim'].iloc[0]
    fig = go.Figure()
    for r in T['mapa_ras'].itertuples():
        com_dado = isinstance(r.grupo_predominante, str)
        cor = COR_GRUPO.get(r.grupo_predominante, COR_NEUTRA) if com_dado else COR_NEUTRA
        if com_dado:
            gs = str(r.grupos).split(',')
            txt = (f"<b>{r.ra}</b><br>Grupo predominante: {NOME.get(r.grupo_predominante, '—')}"
                   + ("<br>Segmentos em mais de um grupo: " + ', '.join(gs) if len(gs) > 1 else ''))
        else:
            txt = f"<b>{r.ra}</b><br>Sem segmentos na PDAD Rural 2022"
        xs, ys = _poligonos(r.caminho)
        fig.add_trace(go.Scatter(x=xs, y=ys, mode='lines', fill='toself', fillcolor=cor, opacity=1 if com_dado else .6,
                                 line=dict(color='white', width=.8), hoveron='fills', text=txt, hoverinfo='text', showlegend=False))
    for g in G.index:
        fig.add_trace(go.Scatter(x=[None], y=[None], mode='markers', marker=dict(size=12, color=COR_GRUPO[g]), name=NOME[g], hoverinfo='skip'))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode='markers', marker=dict(size=12, color=COR_NEUTRA), name='Sem segmentos na PDAD Rural', hoverinfo='skip'))
    fig.update_layout(xaxis=dict(range=[0, W], visible=False, constrain='domain'), yaxis=dict(range=[H, 0], visible=False, scaleanchor='x'),
                      legend=dict(orientation='h', y=-0.05), hoverlabel=dict(bgcolor='white'), hovermode='closest')
    return grafico(fig, 560)

# ---------------- perfil dos grupos
def _blocos(bloco):
    p = PERFIL[PERFIL.bloco == bloco]
    return p
VAR_PERFIL = [v for v in PERFIL[PERFIL.bloco == 'perfil'].variavel.unique() if v != 'ivs_df']
VAR_VALID = list(PERFIL[PERFIL.bloco == 'valid'].variavel.unique())

def fig_perfil(var_lista, bloco):
    fig = go.Figure()
    p = PERFIL[(PERFIL.bloco == bloco) & PERFIL.variavel.isin(var_lista)].copy()
    if bloco == 'perfil':  # proporções (0-1) -> %
        p[['estimativa', 'ic_inf', 'ic_sup']] *= 100
    for g in G.index:
        d = p[p.grupo == g].set_index('variavel').reindex(var_lista)
        fig.add_trace(go.Bar(y=[ROTULO_VAR.get(v, v) for v in d.index], x=d.estimativa, orientation='h', name=NOME[g], marker_color=COR_GRUPO[g],
                             error_x=dict(type='data', symmetric=False, array=(d.ic_sup - d.estimativa).values, arrayminus=(d.estimativa - d.ic_inf).values, thickness=1),
                             hovertemplate='%{y}<br>%{x:.2f} (IC 95%: ' + '%{customdata[0]:.2f} a %{customdata[1]:.2f})<extra>' + NOME[g] + '</extra>',
                             customdata=np.c_[d.ic_inf, d.ic_sup]))
    fig.update_layout(barmode='group', yaxis=dict(autorange='reversed'), xaxis_title='% (IC 95%)', legend=dict(orientation='h', y=-0.12))
    return fig

def perfil_secao():
    # proporções (0-1) num gráfico; renda e escolaridade em escalas próprias, em tabela
    prop = [v for v in VAR_PERFIL if v not in ('renda_domiciliar_pc', 'escolaridade_adulto')]
    p = PERFIL[PERFIL.bloco == 'perfil'].pivot(index='variavel', columns='grupo', values='estimativa')
    escala = pd.DataFrame({'Indicador': ['Renda domiciliar per capita (R$)', 'Escolaridade do adulto (anos)', 'IVS-DF'],
                           **{f'Grupo {g}': [f"{p.loc['renda_domiciliar_pc', g]:,.0f}".replace(',', '.'), f"{p.loc['escolaridade_adulto', g]:.1f}".replace('.', ','),
                                             f"{p.loc['ivs_df', g]:.2f}".replace('.', ',')] for g in G.index}})
    return [
        cartao("Indicadores de formação dos grupos (proporções de domicílios/moradores)", grafico(fig_perfil(prop, 'perfil'), 520),
               nota="Barras de erro: intervalo de confiança de 95%, por bootstrap dos domicílios."),
        cartao("Renda, escolaridade e vulnerabilidade", tabela(escala), nota="Estimativas ponderadas por grupo. O IVS-DF não entra na formação dos grupos."),
        cartao("Validação externa: variáveis que NÃO entraram na formação dos grupos", grafico(fig_perfil(VAR_VALID, 'valid'), 460),
               nota="Insegurança alimentar (EBIA), inscrição no CadÚnico, benefícios sociais e posse do imóvel são usados só para conferir os grupos depois de formados. "
                    "Entre elas, só a inscrição no CadÚnico resiste à incerteza da partição e ao controle por RA; as demais diferenças devem ser lidas como indicativas."),
    ]

# ---------------- segmentos
def lista_ras(): return sorted(SEG.ra.unique())

def fig_segmentos(filtro_grupo, filtro_ra):
    d = SEG.copy()
    if filtro_grupo: d = d[d.grupo.isin(filtro_grupo)]
    if filtro_ra: d = d[d.ra.isin(filtro_ra)]
    d = d.assign(seg=d.ra + ' — ' + d.subpopulacao).sort_values(['grupo', 'saneamento'])
    fig = go.Figure(go.Scatter(x=d.saneamento, y=d.renda_pc, mode='markers', text=d.seg, customdata=np.c_[d.grupo, d.amostra_n, d.situacao, d.coligacao],
        marker=dict(size=np.clip(np.sqrt(d.dom_expandidos) / 3, 6, 40), color=[COR_GRUPO[g] for g in d.grupo], line=dict(color='white', width=1), opacity=.85),
        hovertemplate='<b>%{text}</b><br>Grupo %{customdata[0]} · situação %{customdata[2]}<br>Amostra: %{customdata[1]} dom.<br>Coligação: %{customdata[3]:.2f}<br>'
                      'Saneamento adequado: %{x}%<br>Renda per capita: R$ %{y:,.0f}<extra></extra>'))
    fig.update_layout(xaxis_title='Solução sanitária estruturada (% dos domicílios)', yaxis_title='Renda domiciliar per capita (R$)')
    return fig

def tabela_segmentos(filtro_grupo, filtro_ra):
    d = SEG.copy()
    if filtro_grupo: d = d[d.grupo.isin(filtro_grupo)]
    if filtro_ra: d = d[d.ra.isin(filtro_ra)]
    d = d.sort_values(['grupo', 'ra', 'subpopulacao'])
    out = pd.DataFrame({'RA': d.ra, 'Subpopulação': d.subpopulacao, 'Grupo': d.grupo, 'Situação': d.situacao, 'Amostra (dom.)': d.amostra_n,
                        'Dom. expandidos': d.dom_expandidos, 'Renda pc (R$)': d.renda_pc, 'Saneamento %': d.saneamento, 'Pavimentação %': d.pavimentacao,
                        'Banda larga %': d.banda_larga, 'Coligação': d.coligacao.round(2)})
    return tabela(out)

# ---------------- modelos e estabilidade
def secao_modelos():
    ids = ['M0_antigo_K3', 'M1_revisado_K3', 'M2_semEscadas_K3', 'M2b_aguaILR_K3']
    a = T['ari_modelos'].set_index('modelo').loc[ids, ids]
    rot = {'M0_antigo_K3': 'M0', 'M1_revisado_K3': 'M1', 'M2_semEscadas_K3': 'M2 (principal)', 'M2b_aguaILR_K3': 'M2b'}
    fig = go.Figure(go.Heatmap(z=a.values, x=[rot[i] for i in ids], y=[rot[i] for i in ids], zmin=0, zmax=1, colorscale='Greens', text=a.round(2).values, texttemplate='%{text}'))
    fig.update_layout(yaxis=dict(autorange='reversed'))
    m = T['modelos'].set_index('id').loc[ids]
    tab = pd.DataFrame({'Modelo': [rot[i] for i in ids], 'K': 3, 'Variáveis': m.vars.values, 'Silhueta': m.silh.round(3).values,
                        'Menor grupo (%)': m.menor.round(1).values, 'ARI bootstrap': m.boot.round(2).values, 'ARI nulo': m.boot_nulo.round(2).values})
    return [cartao("Concordância entre modelos (ARI)", grafico(fig, 360),
                   nota="M0 e M1 são comparação; M2 é o modelo principal; M2b é análise de sensibilidade (água em transformação ILR)."),
            cartao("Comparação dos modelos (K = 3)", tabela(tab))]

def secao_estabilidade():
    r = T['estabilidade_resumo'].set_index('teste')
    k = T['escolha_k']
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=k.K, y=k.silh, name='Silhueta', mode='lines+markers', marker_color='#1b4965'))
    fig.add_trace(go.Scatter(x=k.K, y=k.est, name='Estabilidade (ARI)', mode='lines+markers', marker_color='#b5432a'))
    fig.update_layout(xaxis_title='Número de grupos (K)', legend=dict(orientation='h', y=-0.25))
    b = r.loc['bootstrap_domicilios']
    return [
        html.Div(className="grid grid-cols-1 md:grid-cols-3 gap-4", children=[
            kpi(f"{b.obs:.2f}".replace('.', ','), "ARI médio do bootstrap de domicílios"),
            kpi(f"{b.nulo:.2f}".replace('.', ','), "ARI de um nulo sem grupos"),
            kpi(f"p = {b.p:.2f}".replace('.', ','), "Teste contra o nulo"),
        ]),
        aviso("O ARI observado fica próximo do nulo: a estrutura é fraca. Os grupos descrevem um gradiente de urbanização formal recortado em categorias descritivas, "
              "não tipos naturais. Nenhum K supera o nulo que preserva a covariância dos componentes, e K = 2 é o mais estável. Devem ser lidos como hipóteses para investigar.", "Leitura"),
        cartao("Escolha de K: silhueta e estabilidade", grafico(fig, 320)),
    ]


# ---------------- variação e espaço (TCC, cap. 6)
def secao_variacao():
    if not F: return [aviso("Tabelas desta aba não encontradas em dados_tcc/.", "Dados indisponíveis")]
    v = F['variancia']
    fig = go.Figure()
    for col, nome, cor in (('ra', 'RA', '#1b4965'), ('subpop', 'Subpopulação', '#e0a43f'), ('segmento', 'Segmento (RA × subpop.)', '#62b6cb'), ('dentro', 'Dentro do segmento', '#c9cfcb')):
        fig.add_trace(go.Bar(y=v.indicador, x=v[col], orientation='h', name=nome, marker_color=cor, hovertemplate='%{y}<br>' + nome + ': %{x:.1f}%<extra></extra>',
                             visible=True if col != 'segmento' else 'legendonly'))
    fig.update_layout(barmode='group', yaxis=dict(autorange='reversed'), xaxis_title='% da variância entre domicílios', legend=dict(orientation='h', y=-0.15))
    icc = F['icc_escores'].copy()
    t_icc = pd.DataFrame({'Componente (nos 49 segmentos)': icc.componente, 'R² da RA (%)': icc.r2_ra.map(_v), 'R² da subpop. (%)': icc.r2_sub.map(_v), 'ICC da RA': icc.icc_ra.map(lambda x: _v(x, 2))})
    m = F['moran']
    mp = m.pivot(index='variavel', columns='vizinhanca', values=['I', 'p'])
    t_m = pd.DataFrame({'Variável (média por RA)': mp.index,
                        'Moran I (Queen)': [f"{_v(mp.loc[i, ('I', 'Queen')], 2)} (p = {_v(mp.loc[i, ('p', 'Queen')], 3)})" for i in mp.index],
                        'Moran I (k-NN, k=4)': [f"{_v(mp.loc[i, ('I', 'k-NN (k=4)')], 2)} (p = {_v(mp.loc[i, ('p', 'k-NN (k=4)')], 3)})" for i in mp.index]})
    j = F['joincount'].iloc[0]
    return [
        html.Div(className="grid grid-cols-1 md:grid-cols-3 gap-4", children=[
            kpi("5,7% · 12,0%", "da variância média entre domicílios está na RA e no segmento"),
            kpi("82,1%", "está entre domicílios do mesmo segmento"),
            kpi(f"{int(j.vinculos_mesmo_grupo)} vs {_v(j.esperado_nulo)}", f"vínculos entre RAs vizinhas do mesmo grupo (observado vs nulo; p = {_v(j.p_perm, 3)})"),
        ]),
        aviso("O território, e não a rubrica de subpopulação, é o que mais organiza a infraestrutura (água, saneamento, pavimentação). Mesmo assim, 68% a 97% da variação "
              "está entre domicílios do mesmo segmento: a tipologia descreve uma parte pequena da variação e não descreve cada domicílio.", "Leitura"),
        cartao("Variância dos indicadores por nível (domicílios)", grafico(fig, 420),
               nota="Razões de somas de quadrados (ANOVA) sobre os 5.075 domicílios. Clique na legenda para mostrar o segmento (RA × subpopulação)."),
        cartao("Escores dos componentes: RA, subpopulação e correlação intraclasse", tabela(t_icc),
               nota="O R² da RA é inflado (24 níveis para 49 observações); o ICC do modelo misto é mais informativo."),
        cartao("Autocorrelação espacial (I de Moran global, 999 permutações)", tabela(t_m),
               nota="Unidade = RA, média ponderada pelos domicílios expandidos. Sem correção para múltiplas comparações; resultados dependem da vizinhança."),
    ]

# ---------------- conectividade e territórios piloto
PILOTOS = ['Santa Maria', 'Gama', 'Paranoá']

def secao_pilotos():
    if not F: return [aviso("Tabelas desta aba não encontradas em dados_tcc/.", "Dados indisponíveis")]
    af = F['af_componentes'].sort_values('D4')
    fig = go.Figure(go.Bar(y=af.ra, x=af.D4, orientation='h', marker_color=[COR_GRUPO.get(g, COR_NEUTRA) for g in af.grupo],
                           hovertemplate='%{y}<br>Escore de conectividade: %{x:.2f}<extra></extra>'))
    fig.update_layout(xaxis_title='Escore de conectividade (D4) na Agricultura Familiar', yaxis=dict(autorange='reversed'))
    for g in G.index:
        fig.add_trace(go.Scatter(x=[None], y=[None], mode='markers', marker=dict(size=12, color=COR_GRUPO[g]), name=NOME[g], hoverinfo='skip'))
    fig.update_layout(legend=dict(orientation='h', y=-0.15))
    d = SEG[SEG.ra.isin(PILOTOS)].sort_values(['ra', 'subpopulacao'])
    t = pd.DataFrame({'RA': d.ra, 'Subpopulação': d.subpopulacao, 'Grupo': d.grupo, 'Amostra (dom.)': d.amostra_n, 'Dom. expandidos': d.dom_expandidos,
                      'Renda pc (R$)': d.renda_pc, 'Água %': d.agua, 'Saneamento %': d.saneamento, 'Pavimentação %': d.pavimentacao, 'Banda larga %': d.banda_larga, 'Coligação': d.coligacao.round(2)})
    return [
        aviso("Gama, Paranoá e Santa Maria são as RAs da pesquisa de campo do grupo Agrotec. Santa Maria tem um único segmento na amostra (Agricultura Empresarial); "
              "Gama e Paranoá têm segmentos em dois grupos cada, com grande distância interna na água e na pavimentação.", "Territórios piloto"),
        cartao("Conectividade da agricultura familiar por RA (escore D4)", grafico(fig, 460),
               nota="Escore do componente tecnológico-conectividade, por RA, na subpopulação Agricultura Familiar. Cor = grupo do segmento. Os escores contínuos devem ser preferidos aos rótulos de grupo."),
        cartao("Segmentos das RAs piloto", tabela(t), nota="Coligação: proporção das repetições do bootstrap em que o segmento fica no mesmo grupo do grupo de referência."),
    ]

# ---------------- apoio à produção (exploratório)
ROT_APOIO = [('incentivo', 'Incentivo à produção (já recebeu)'), ('Pronaf', 'Pronaf (entre os beneficiários)'), ('ATER', 'ATER (entre os beneficiários)'),
             ('Fomento', 'Fomento rural (entre os beneficiários)'), ('FCO', 'FCO (entre os beneficiários)'), ('outorga', 'Outorga de uso da água'),
             ('beneficio', 'Benefício de programa social'), ('pediu_auxilio', 'Pediu auxílio governamental (via internet)'), ('cnpj', 'Possui CNPJ (ocupados)'),
             ('pix', 'Transações financeiras pela internet (PIX)'), ('curso_agr', 'Curso profissional agrícola em andamento')]

def secao_apoio():
    if not F: return [aviso("Tabelas desta aba não encontradas em dados_tcc/.", "Dados indisponíveis")]
    a = F['apoio_grupo']; kw = F['apoio_kw'].set_index('var')
    linhas = []
    for v, rot in ROT_APOIO:
        r = {'Indicador (%)': rot}
        for g in ['A', 'B', 'C', 'Total']:
            x = a[(a['var'] == v) & (a.grupo == g)]
            if len(x):
                x = x.iloc[0]; r[g if g != 'Total' else 'Total'] = _v(x.p) + ('ᵃ' if x.k < 30 and v in ('Pronaf', 'ATER', 'Fomento', 'FCO') else '')
        r['Kruskal-Wallis (p)'] = _v(kw.loc[v, 'p'], 3) if v in kw.index else '—'
        linhas.append(r)
    ic = a[(a['var'] == 'incentivo')].set_index('grupo')
    fig = go.Figure(go.Bar(x=[NOME[g] for g in G.index], y=[ic.loc[g, 'p'] for g in G.index], marker_color=[COR_GRUPO[g] for g in G.index],
                           error_y=dict(type='data', symmetric=False, array=[ic.loc[g, 'hi'] - ic.loc[g, 'p'] for g in G.index], arrayminus=[ic.loc[g, 'p'] - ic.loc[g, 'lo'] for g in G.index]),
                           hovertemplate='%{x}<br>%{y:.1f}% (IC 95%)<extra></extra>'))
    fig.update_layout(yaxis_title='% de domicílios que já receberam incentivo')
    return [
        aviso("Leitura exploratória. O acesso a incentivo e a assistência técnica é baixo no rural do DF como um todo (5,5% dos domicílios; 318 beneficiários), "
              "e a PDAD Rural não tem a precisão necessária para compará-lo entre territórios. As diferenças entre grupos não são conclusivas.", "Atenção"),
        cartao("Incentivo à produção por grupo", grafico(fig, 340), nota="Barras de erro: IC 95%. Proporções ponderadas entre respostas válidas."),
        cartao("Apoio à produção, acesso a programas e a mercado, por grupo", tabela(pd.DataFrame(linhas)),
               nota="ᵃ Menos de 30 domicílios beneficiários: leitura apenas indicativa. Kruskal-Wallis entre os segmentos (sem correção para comparações múltiplas)."),
    ]

# ---------------- layout
layout = html.Div(className="w-full p-6 md:p-8 bg-background", children=[
    cabecalho("Tipologia dos Territórios Rurais do DF",
              "Resultados do TCC (IESB): clustering de 49 segmentos territoriais (Região Administrativa × subpopulação) da PDAD Rural 2022, modelo principal M2, K = 3."),
    html.Div(className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6", children=[
        kpi(f"{int(tot.n_seg)}", "segmentos analisados"), kpi(f"{int(tot.n_ra)}", "Regiões Administrativas"),
        kpi("5.075", "domicílios na PDAD Rural 2022 (66.540 expandidos)"),
        kpi(f"{int(tot.amostra):,}".replace(',', '.'), f"domicílios nos 49 segmentos ({int(tot.dom):,} expandidos)".replace(',', '.')),
    ]),
    aviso("os grupos são um gradiente de urbanização formal agrupado em três categorias descritivas, e a estrutura é fraca: nenhum número de grupos (K) supera o nulo que preserva a covariância, "
          "e só K = 2 é estável (ver aba Estabilidade). Servem como hipótese de trabalho, não como diagnóstico definitivo. Os segmentos com menos de 5 domicílios na amostra foram excluídos do modelo "
          "(por isso 5.067 dos 5.075 domicílios), e os com menos de 10 são mostrados como não classificáveis.", "Atenção"),
    dcc.Tabs(id='tabs-tip', value='mapa', className="mt-6", children=[
        dcc.Tab(label='Mapa e grupos', value='mapa'), dcc.Tab(label='Perfil dos grupos', value='perfil'), dcc.Tab(label='Segmentos', value='seg'),
        dcc.Tab(label='Modelos', value='modelos'), dcc.Tab(label='Estabilidade', value='estab'),
        dcc.Tab(label='Variação e espaço', value='var'), dcc.Tab(label='Conectividade e pilotos', value='pilotos'), dcc.Tab(label='Apoio à produção', value='apoio'),
    ]),
    html.Div(id='conteudo-tip', className="mt-6 flex flex-col gap-6"),
    rodape_fonte(["Fonte: PDAD Rural 2022 (IPE-DF). Cálculos do TCC, com ponderação amostral. Tabelas agregadas por segmento, sem microdados. Código e resultados (v1.1.0): ",
                  html.A("doi.org/10.5281/zenodo.24373560", href=DOI, target="_blank", className="underline"), "."]),
])

def _mapa_conteudo():
    cards = [html.Div(className="bg-white border border-outline-variant rounded-xl p-4", style={'borderTop': f'4px solid {COR_GRUPO[g]}'}, children=[
        html.Div(NOME[g], className="font-semibold text-primary"),
        html.Div(f"{int(G.loc[g,'n_seg'])} segmentos · {G.loc[g,'pct_dom']:.1f}% dos domicílios".replace('.', ','), className="text-sm text-on-surface-variant"),
    ]) for g in G.index]
    n_multi = int((T['mapa_ras'].grupos.fillna('').str.contains(',')).sum())
    return [html.Div(className="grid grid-cols-1 md:grid-cols-3 gap-4", children=cards),
            cartao("Mapa das RAs por grupo predominante", grafico_mapa,
                   nota=f"Cor = grupo com mais domicílios na RA. {n_multi} RAs têm segmentos em mais de um grupo (detalhe ao passar o mouse). RAs em cinza não têm segmentos na PDAD Rural.")]

grafico_mapa = fig_mapa()

def _seg_conteudo():
    return [html.Div(className="flex flex-wrap gap-4", children=[
        dcc.Dropdown(id='f-grupo', options=[{'label': NOME[g], 'value': g} for g in G.index], multi=True, placeholder='Grupo', className="w-72"),
        dcc.Dropdown(id='f-ra', options=lista_ras(), multi=True, placeholder='Região Administrativa', className="w-72")]),
        cartao("Saneamento × renda, por segmento", html.Div(id='graf-seg'), nota="Tamanho do ponto proporcional ao número de domicílios expandidos."),
        cartao("Tabela de segmentos", html.Div(id='tab-seg'),
               nota="Situação: E = estável (fica junto do próprio grupo em 60% ou mais das réplicas do bootstrap); F = fronteira (menos de 60%); NC = não classificável (menos de 10 domicílios na amostra). "
                    "Coligação: proporção das réplicas em que o segmento permanece junto do seu grupo.")]

@callback(Output('conteudo-tip', 'children'), Input('tabs-tip', 'value'))
def troca_aba(v):
    if v == 'mapa': return _mapa_conteudo()
    if v == 'perfil': return perfil_secao()
    if v == 'seg': return _seg_conteudo()
    if v == 'modelos': return secao_modelos()
    if v == 'var': return secao_variacao()
    if v == 'pilotos': return secao_pilotos()
    if v == 'apoio': return secao_apoio()
    return secao_estabilidade()

@callback(Output('graf-seg', 'children'), Output('tab-seg', 'children'), Input('f-grupo', 'value'), Input('f-ra', 'value'))
def atualiza_seg(g, r):
    return grafico(fig_segmentos(g, r), 420), tabela_segmentos(g, r)
