"""Protótipo: modelo bayesiano do acesso a incentivos à produção (PDAD Rural 2022, domicílios próprios).

Tabelas agregadas geradas pelo notebook v3 (P2_v3_Incentivos_Bayes.ipynb, seção 16). Associações, não causalidade.
"""
import numpy as np, pandas as pd
import plotly.graph_objects as go
from dash import html, dcc, Input, Output, callback
from data_pipeline_tcc import bayes, tipologia, COR_GRUPO, COR_NEUTRA
from pages._comum import cabecalho, cartao, kpi, aviso, grafico, tabela, rodape_fonte
from pages._tipologia_conteudo import _poligonos

B = bayes()
TOT = B['totais'].iloc[0]
RA = B['ra']; SEG = B['segmentos']; VAL = B['validacao'].set_index('modelo')
PROGS = ['credito', 'ater', 'fomento', 'outro']
ROT_PROG = {'credito': 'Crédito (Pronaf, FCO, PNCF)', 'ater': 'ATER', 'fomento': 'Fomento', 'outro': 'Outro'}
COR_PROG = {'credito': '#1b6ca8', 'ater': '#2e7d4f', 'fomento': '#e0a43f', 'outro': '#8c8c8c'}
PILOTOS = ['Gama', 'Paranoá', 'Santa Maria']
_p = lambda x, d=1: f"{100 * x:.{d}f}%".replace('.', ',')
_v = lambda x, d=2: f"{x:+.{d}f}".replace('.', ',')
_n = lambda x: f"{int(x):,}".replace(',', '.')

# ---------------- mapa
def _escala(v, vmin, vmax):
    """Verde sequencial (claro → escuro) para v em [vmin, vmax]."""
    cores = np.array([[237, 248, 233], [186, 228, 179], [116, 196, 118], [49, 163, 84], [0, 109, 44]])
    t = 0 if vmax == vmin else float(np.clip((v - vmin) / (vmax - vmin), 0, 1)) * (len(cores) - 1)
    i = min(int(t), len(cores) - 2); c = cores[i] + (cores[i + 1] - cores[i]) * (t - i)
    return f"rgb({int(c[0])},{int(c[1])},{int(c[2])})"

def fig_mapa(coluna='p_algum'):
    T = tipologia(); W, H = T['mapa_dim'].iloc[0]
    r = RA.set_index('ra'); vmax = r[coluna].max()
    fig = go.Figure()
    for m in T['mapa_ras'].itertuples():
        if m.ra in r.index:
            x = r.loc[m.ra]; cor = _escala(x[coluna], 0, vmax)
            txt = (f"<b>{m.ra}</b><br>P(algum incentivo): {_p(x.p_algum)} (IC 95%: {_p(x.p_inf)} a {_p(x.p_sup)})"
                   f"<br>Observado (ponderado): {_p(x.taxa_obs_pond)} · {int(x.eventos)} de {int(x.n_amostra)} domicílios"
                   f"<br>Entre os que recebem: crédito {_p(x.comp_credito, 0)}, ATER {_p(x.comp_ater, 0)}"
                   + ("<br><i>Amostra pequena: leitura só indicativa</i>" if x.amostra_pequena else ''))
        else:
            cor, txt = COR_NEUTRA, f"<b>{m.ra}</b><br>Sem domicílios próprios na amostra"
        xs, ys = _poligonos(m.caminho)
        fig.add_trace(go.Scatter(x=xs, y=ys, mode='lines', fill='toself', fillcolor=cor, line=dict(color='white', width=.8),
                                 hoveron='fills', text=txt, hoverinfo='text', showlegend=False))
    # barra de cores
    fig.add_trace(go.Scatter(x=[None], y=[None], mode='markers', hoverinfo='skip', showlegend=False,
                             marker=dict(colorscale=[[0, _escala(0, 0, 1)], [1, _escala(1, 0, 1)]], cmin=0, cmax=100 * vmax, color=[0], showscale=True,
                                         colorbar=dict(title='%', thickness=12, len=.6))))
    fig.update_layout(xaxis=dict(range=[0, W], visible=False, constrain='domain'), yaxis=dict(range=[H, 0], visible=False, scaleanchor='x'),
                      hoverlabel=dict(bgcolor='white'), hovermode='closest')
    return fig

def tabela_ra():
    d = RA.sort_values('p_algum', ascending=False)
    return tabela(pd.DataFrame({
        'RA': d.ra + np.where(d.amostra_pequena, ' *', ''), 'Domicílios (amostra)': d.n_amostra, 'Observado (pond.)': d.taxa_obs_pond.map(_p),
        'Previsto': d.p_algum.map(_p), 'IC 95%': [f"{_p(a)} a {_p(b)}" for a, b in zip(d.p_inf, d.p_sup)],
        'Crédito | recebe': d.comp_credito.map(lambda x: _p(x, 0)), 'ATER | recebe': d.comp_ater.map(lambda x: _p(x, 0)),
        'Escritórios Emater': d.escritorios_emater}))

def secao_mapa():
    return [
        cartao("Probabilidade prevista de já ter recebido incentivo à produção, por RA", grafico(fig_mapa(), 560),
               nota="Média dos domicílios próprios da RA, ponderada pelo peso amostral corrigido (pós-estratificação). Passe o mouse para ver o intervalo e a composição."),
        cartao("Tabela por RA", tabela_ra(),
               nota="* Menos de 15 domicílios próprios na amostra: intervalo largo, leitura só indicativa. A composição entre programas (crédito, ATER) vale para as RAs da amostra; "
                    "na validação deixando uma RA de fora, o tipo de programa não foi previsível. Escritórios: lista atual da Emater-DF, não a de 2022."),
    ]

# ---------------- segmentos e pilotos
def fig_pilotos():
    d = SEG[SEG.ra.isin(PILOTOS)].sort_values(['ra', 'p_algum'])
    fig = go.Figure(go.Scatter(x=100 * d.p_algum, y=d.segmento, mode='markers', marker=dict(size=10, color=[COR_GRUPO.get(g, COR_NEUTRA) for g in d.grupo]),
                               error_x=dict(type='data', symmetric=False, array=100 * (d.p_sup - d.p_algum), arrayminus=100 * (d.p_algum - d.p_inf), thickness=1.2),
                               customdata=np.c_[d.grupo, d.n_amostra, d.eventos], hovertemplate='<b>%{y}</b><br>%{x:.1f}% · grupo %{customdata[0]}<br>'
                               '%{customdata[2]} de %{customdata[1]} domicílios na amostra<extra></extra>'))
    fig.update_layout(xaxis_title='P(já recebeu algum incentivo), % (IC 95%)', yaxis=dict(autorange='reversed'))
    return fig

def tabela_seg(ras=None, grupos=None):
    d = SEG.copy()
    if ras: d = d[d.ra.isin(ras)]
    if grupos: d = d[d.grupo.isin(grupos)]
    d = d.sort_values('p_algum', ascending=False)
    return tabela(pd.DataFrame({'Segmento': d.segmento + np.where(d.amostra_pequena, ' *', ''), 'Grupo': d.grupo, 'Domicílios': d.n_amostra,
                                'Eventos': d.eventos, 'Previsto': d.p_algum.map(_p), 'IC 95%': [f"{_p(a)} a {_p(b)}" for a, b in zip(d.p_inf, d.p_sup)],
                                'Crédito | recebe': d.comp_credito.map(lambda x: _p(x, 0)), 'ATER | recebe': d.comp_ater.map(lambda x: _p(x, 0))}))

def secao_seg():
    return [
        cartao("Territórios piloto do grupo Agrotec (Gama, Paranoá, Santa Maria)", grafico(fig_pilotos(), 380),
               nota="Cor = grupo da tipologia do TCC. Barras: intervalo de 95% a posteriori."),
        html.Div(className="flex flex-wrap gap-4", children=[
            dcc.Dropdown(id='inc-f-ra', options=sorted(SEG.ra.unique()), multi=True, placeholder='Região Administrativa', className="w-72"),
            dcc.Dropdown(id='inc-f-grupo', options=['A', 'B', 'C'], multi=True, placeholder='Grupo da tipologia', className="w-56")]),
        cartao("Segmentos (RA × subpopulação)", html.Div(id='inc-tab-seg', children=tabela_seg()),
               nota="* Menos de 15 domicílios próprios na amostra. O efeito de cada segmento é encolhido para a média quando há poucos dados (modelo hierárquico)."),
    ]

# ---------------- quem recebe
def fig_coef():
    c = B['coef_etapa1'].iloc[::-1]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=np.exp(c.v3_media), y=c.rotulo, mode='markers', name='v3', marker=dict(color='#012d1d', size=9),
                             error_x=dict(type='data', symmetric=False, array=np.exp(c.v3_sup) - np.exp(c.v3_media), arrayminus=np.exp(c.v3_media) - np.exp(c.v3_inf)),
                             hovertemplate='%{y}<br>razão de chances %{x:.2f}<extra>v3</extra>'))
    p2 = c.dropna(subset=['p2_media'])
    fig.add_trace(go.Scatter(x=np.exp(p2.p2_media), y=p2.rotulo, mode='markers', name='P2', marker=dict(color='#9aa19c', size=7, symbol='diamond'),
                             hovertemplate='%{y}<br>razão de chances %{x:.2f}<extra>P2</extra>'))
    fig.add_vline(x=1, line_color='#414844', line_width=1)
    fig.update_layout(xaxis=dict(type='log', title='Razão de chances (escala log; 1 = sem associação)', tickvals=[0.25, 0.5, 1, 2, 4, 8],
                                 ticktext=['0,25', '0,5', '1', '2', '4', '8']), legend=dict(orientation='h', y=-0.1))
    return fig

def secao_quem():
    return [
        aviso("cada ponto é a razão de chances de já ter recebido incentivo, mantidas as demais características. Acima de 1, mais chance; abaixo, menos. "
              "As variáveis contínuas estão por 1 desvio-padrão. São associações: CadÚnico e outorga, por exemplo, podem ser consequência dos programas."),
        cartao("Características do domicílio associadas ao incentivo (etapa 1)", grafico(fig_coef(), 640),
               nota="Ponto escuro: v3, com intervalo de 95% a posteriori. Losango cinza: P2, para as variáveis que já estavam nela. "
                    "Os escores da PCA do TCC no nível do segmento não acrescentaram poder de previsão e ficaram fora do modelo do app."),
    ]

# ---------------- qual programa
def fig_etapa2():
    c = B['coef_etapa2']; c = c[c.programa.isin(['ATER', 'Fomento', 'Outro'])]
    vars_ = ['escritura', 'produtor', 'cadunico', 'apos_rural', 'sub_assentamento', 'pc_urb_formal', 'escritorios']
    fig = go.Figure()
    for pg, cor in [('ATER', COR_PROG['ater']), ('Fomento', COR_PROG['fomento']), ('Outro', COR_PROG['outro'])]:
        d = c[c.programa == pg].set_index('variavel').reindex(vars_)
        fig.add_trace(go.Bar(y=d.rotulo, x=d.media, orientation='h', name=f'{pg} vs crédito', marker_color=cor,
                             error_x=dict(type='data', symmetric=False, array=d.sup - d.media, arrayminus=d.media - d.inf, thickness=1),
                             hovertemplate='%{y}<br>%{x:.2f}<extra>' + pg + ' vs crédito</extra>'))
    fig.add_vline(x=0, line_color='#414844', line_width=1)
    fig.update_layout(barmode='group', yaxis=dict(autorange='reversed'), xaxis_title='log-chance contra o crédito (IC 95%)', legend=dict(orientation='h', y=-0.12))
    return fig

def secao_qual():
    t = B['territorio_programas']
    rho = t[(t.tipo == 'correlacao') & (t.item == 'Crédito × ATER')].iloc[0]
    sig = t[t.tipo == 'desvio_segmento'].set_index('item')
    return [
        html.Div(className="grid grid-cols-1 md:grid-cols-3 gap-4", children=[
            kpi(f"{_n(TOT.credito)} · {_n(TOT.ater)} · {_n(TOT.fomento)} · {_n(TOT.outro)}", "crédito · ATER · fomento · outro, entre os domicílios com programa conhecido"),
            kpi(f"ρ = {_v(rho.media)}", f"correlação territorial entre crédito e ATER (IC 95%: {_v(rho.inf)} a {_v(rho.sup)})"),
            kpi(f"{sig.loc['ATER', 'media']:.2f}".replace('.', ','), f"variação da ATER entre segmentos (desvio-padrão; crédito: {sig.loc['Crédito', 'media']:.2f})".replace('.', ',')),
        ]),
        cartao("O que diferencia os programas entre os que recebem (etapa 2)", grafico(fig_etapa2(), 460),
               nota="Log-chance de cada programa contra o crédito. Escritura e condição de produtor puxam para o crédito; a urbanização formal do segmento e os escritórios "
                    "da Emater na RA puxam para a ATER; o fomento aparece sobretudo nos assentamentos. Os escritórios foram estimados num modelo à parte."),
        aviso("crédito e ATER são acessos distintos. Nos territórios, a propensão a um não diz nada sobre o outro, e a ATER é o programa mais concentrado. "
              "Na validação deixando uma RA de fora, nenhum modelo previu o tipo de programa melhor que a composição média do DF: a escolha do programa depende "
              "da oferta local, que a PDAD não mede.", "Leitura"),
    ]

# ---------------- evolução P2 → v3 e validação
def tabela_validacao():
    ordem = ['Nulo', 'S0', 'S1', 'S1e', 'S2', 'S3', 'S4']
    d = VAL.loc[ordem]
    return tabela(pd.DataFrame({
        'Modelo': [f"{m} · {d.loc[m, 'descricao']}" for m in ordem],
        'AUC (LOO)': [f"{x:.3f}".replace('.', ',') if pd.notna(x) else '—' for x in d.auc_loo],
        'PR-AUC (LOO)': [f"{x:.3f}".replace('.', ',') if pd.notna(x) else '—' for x in d.prauc_loo],
        'AUC (RA fora)': [f"{x:.3f}".replace('.', ',') for x in d.cv_auc], 'PR-AUC (RA fora)': [f"{x:.3f}".replace('.', ',') for x in d.cv_prauc],
        'Ganho vs P2 (RA fora)': [f"{x:+.1f}".replace('.', ',') for x in d.cv_delta_p2], 'Previsto/observado': [f"{x:.2f}".replace('.', ',') for x in d.cv_prev_obs]}))

def tabela_perfis():
    p = B['perfis']
    return tabela(pd.DataFrame({'Perfil': p.perfil, 'Amostra': p.amostra, 'Modelo': p.modelo, 'P(algum)': p.p_algum.map(_p),
                                'IC 95%': [f"{_p(a)} a {_p(b)}" if pd.notna(a) else '—' for a, b in zip(p.p_inf, p.p_sup)],
                                'Crédito/Pronaf | recebe': [_p(x, 0) if pd.notna(x) else '—' for x in p.comp_credito.fillna(p.get('comp_pronaf'))],
                                'ATER | recebe': [_p(x, 0) if pd.notna(x) else '—' for x in p.comp_ater]}))

def secao_evolucao():
    s0, s1 = VAL.loc['S0'], VAL.loc['S1']
    return [
        html.Div(className="grid grid-cols-1 md:grid-cols-3 gap-4", children=[
            kpi(f"{s0.cv_auc:.2f} → {s1.cv_auc:.2f}".replace('.', ','), "AUC numa RA que o modelo não viu (P2 → v3)"),
            kpi(f"{s0.cv_prauc:.2f} → {s1.cv_prauc:.2f}".replace('.', ','), f"PR-AUC numa RA nova (sem modelo: {VAL.loc['Nulo', 'cv_prauc']:.2f})".replace('.', ',')),
            kpi(f"{s1.cv_ras_melhora}", "RAs em que o v3 prevê melhor que a P2"),
        ]),
        cartao("Comparação dos modelos", tabela_validacao(),
               nota="LOO: validação cruzada aproximada, um domicílio por vez, com o território dele já visto pelo modelo. RA fora: cada uma das 23 RAs é retirada e prevista por um modelo que não a viu. "
                    "Ganho: diferença de log score em relação à P2 (maior é melhor). A P2 não supera a taxa média numa RA nova; o v3 sim. Território (RA, escores da PCA, grupos) não melhora a previsão."),
        cartao("Territórios piloto: P2 × v3", tabela_perfis(),
               nota="Domicílio médio do segmento. Na P2, a coluna de crédito é só o Pronaf (FCO e PNCF estavam em Outros). O v3 prevê menos que a P2 porque as novas covariáveis "
                    "do domicílio explicam parte do que antes ficava no efeito do segmento."),
        aviso("a P2 (trabalho de Inferência Bayesiana) comparou máxima verossimilhança e Bayes e mostrou que o efeito do segmento era o maior ganho de ajuste. "
              "O v3 acrescentou covariáveis do domicílio (produtor, aposentadoria rural, CadÚnico, água, documentação, tempo de moradia rural), separou crédito e ATER "
              "num modelo em duas etapas e testou os componentes do TCC, a oferta local, os pesos amostrais e a previsão fora da amostra.", "De onde veio"),
    ]

# ---------------- visão geral
def secao_visao():
    s1 = VAL.loc['S1']
    return [
        html.Div(className="grid grid-cols-2 md:grid-cols-4 gap-4", children=[
            kpi(_p(TOT.taxa_ponderada), "dos domicílios próprios já receberam incentivo (ponderado)"),
            kpi(_n(TOT.eventos), f"domicílios com incentivo na amostra, de {_n(TOT.domicilios)}"),
            kpi(f"{s1.cv_auc:.2f}".replace('.', ','), "AUC ao prever uma RA que o modelo não viu"),
            kpi(f"{int(TOT.segmentos)} · {int(TOT.ras)}", "segmentos · RAs"),
        ]),
        cartao("O que o modelo faz", html.Ul(className="list-disc pl-5 text-sm space-y-1", children=[
            html.Li([html.Strong("Etapa 1, quem recebe: "), "regressão logística bayesiana hierárquica, com características do domicílio e um efeito para cada segmento (RA × subpopulação)."]),
            html.Li([html.Strong("Etapa 2, qual programa: "), "entre os que receberam, logit multinomial (crédito, ATER, fomento, outro), com priori hierárquica que empresta força entre programas."]),
            html.Li([html.Strong("Previsões por RA e segmento: "), "médias dos domicílios próprios, ponderadas pelo peso amostral, com intervalo de 95% a posteriori."]),
        ])),
        cartao("O que ele não faz", html.Ul(className="list-disc pl-5 text-sm space-y-1", children=[
            html.Li("Não mede efeito causal: mostra associações. Ser inscrito no CadÚnico ou ter outorga pode ser consequência do programa."),
            html.Li("Não prevê o tipo de programa numa RA fora da amostra: isso depende da oferta local (escritórios, equipes, projetos), que a PDAD não mede."),
            html.Li("Não substitui o levantamento de campo: as previsões para os territórios piloto devem ser conferidas com os dados coletados."),
        ])),
        aviso(f"os números desta página não são os da aba Apoio à produção de /tipologia (5,5% e 318 beneficiários). Lá, a base são os 4.926 domicílios com resposta válida sobre incentivo. "
              f"Aqui, a base são os {_n(TOT.domicilios)} domicílios próprios com todas as covariáveis do modelo, dos quais {_n(TOT.eventos)} receberam incentivo "
              f"({_p(TOT.taxa_ponderada)} ponderado). Os dois recortes são válidos, mas respondem a universos diferentes.", "Base de cálculo"),
        aviso("protótipo em revisão pela orientadora. Números e textos podem mudar.", "Status"),
    ]

# ---------------- layout
layout = html.Div(className="w-full p-6 md:p-8 bg-background", children=[
    cabecalho("Incentivos à produção · modelo bayesiano (protótipo)",
              "Quem já recebeu incentivo à produção (crédito, ATER, fomento) entre os domicílios rurais próprios do DF, e o que diferencia os programas. PDAD Rural 2022."),
    dcc.Tabs(id='tabs-inc', value='visao', className="mt-2", children=[
        dcc.Tab(label='Visão geral', value='visao'), dcc.Tab(label='Mapa e RAs', value='mapa'), dcc.Tab(label='Segmentos e pilotos', value='seg'),
        dcc.Tab(label='Quem recebe', value='quem'), dcc.Tab(label='Qual programa', value='qual'), dcc.Tab(label='Evolução e validação', value='evol')]),
    html.Div(id='conteudo-inc', className="mt-6 flex flex-col gap-6"),
    rodape_fonte("Fonte: PDAD Rural 2022 (IPE-DF), domicílios próprios com covariáveis completas. Modelo: notebook v3 (PyMC), continuação do trabalho final de "
                 "Inferência Bayesiana; tipologia e pesos do repositório do TCC (v1.1.0). Escritórios da Emater-DF: lista do MDA. Tabelas agregadas, sem microdados."),
])

SECOES = {'visao': secao_visao, 'mapa': secao_mapa, 'seg': secao_seg, 'quem': secao_quem, 'qual': secao_qual, 'evol': secao_evolucao}

@callback(Output('conteudo-inc', 'children'), Input('tabs-inc', 'value'))
def troca_aba(v):
    return SECOES.get(v, secao_visao)()

@callback(Output('inc-tab-seg', 'children'), Input('inc-f-ra', 'value'), Input('inc-f-grupo', 'value'))
def filtra_seg(ras, grupos):
    return tabela_seg(ras, grupos)
