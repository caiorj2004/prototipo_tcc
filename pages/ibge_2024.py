import os
import sys

import dash
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, callback, dcc, html

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components import render_chart_footer
from data_pipeline_2024 import comparavel_pam, load_serie_ibge, total_comparavel_pam

dash.register_page(__name__, path='/ibge', name='IBGE PAM/PPM')

_serie = load_serie_ibge()
df_agri, df_pec = _serie['agricultura'], _serie['pecuaria']
ANOS = sorted({int(a) for a in df_agri['Ano']} | {int(a) for a in df_pec['Ano']}, reverse=True)
ANO = ANOS[0]
PERIODO = f"{ANOS[-1]}–{ANO}" if len(ANOS) > 1 else str(ANO)

COR_ANO, COR_COMP = '#00796b', '#94a3b8'
CORES_LINHA = ['#00796b', '#d97706', '#1d4ed8', '#be185d', '#7c3aed', '#64748b', '#65a30d', '#0891b2']
FONTE = dict(family="Public Sans", color="#64748b")
CARTAO = "w-full bg-surface-container-lowest border border-outline-variant rounded-xl flex flex-col relative overflow-hidden shadow-sm p-card-padding"
ROTULO = "font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider"

# produtos na ordem do valor no ano mais recente em que aparecem
_ult = df_agri.sort_values(['Ano', 'Valor'], ascending=[False, False]).drop_duplicates('Produto')
PRODUTOS = _ult['Produto'].tolist()
REBANHOS = df_pec.sort_values(['Ano', 'Valor'], ascending=[False, False]).drop_duplicates('Produto')['Produto'].tolist()
PADRAO_AGRI = PRODUTOS[:5]
PADRAO_PEC = next((r for r in REBANHOS if r.startswith('Bovinos')), REBANHOS[0] if REBANHOS else None)


def br(v, casas=0):
    return f"{v:,.{casas}f}".replace(',', 'X').replace('.', ',').replace('X', '.')


def reais(v):
    if v >= 1e9:
        return f"R$ {br(v / 1e9, 2)} bi"
    return f"R$ {br(v / 1e6, 1)} mi" if v >= 1e6 else f"R$ {br(v / 1e3)} mil"


def pct(novo, velho):
    p = (novo / velho - 1) * 100
    return f"{'+' if p >= 0 else '−'}{br(abs(p), 1)}%"


def _tem_comp(ano, comp):
    return bool(comp) and comp != 'NENHUM' and int(comp) != int(ano)


def ranking(df, ano, comp, top=None, agricultura=True):
    """Produtos do ano escolhido (top N) com o valor do ano de comparação ao lado."""
    d = df[df['Ano'] == int(ano)].nlargest(top or len(df), 'Valor')[['Codigo', 'Produto', 'Valor']]
    if _tem_comp(ano, comp):
        o = df[df['Ano'] == int(comp)].set_index('Produto')['Valor']
        d['Comparacao'] = d['Produto'].map(o)
        d['Variacao'] = [
            f'não pesquisado em {comp}' if agricultura and not comparavel_pam(c, int(ano), int(comp))
            else ('sem registro' if pd.isna(v0) or v0 == 0 else pct(v, v0))
            for c, v, v0 in zip(d['Codigo'], d['Valor'], d['Comparacao'])]
    return d


def fig_ranking(d, ano, comp, fmt, titulo_x, log=False):
    d = d.iloc[::-1]
    fig = go.Figure()
    tem = 'Comparacao' in d
    if tem:
        fig.add_bar(y=d['Produto'], x=d['Comparacao'], orientation='h', name=str(comp), marker_color=COR_COMP,
                    customdata=[fmt(v) if pd.notna(v) else '' for v in d['Comparacao']],
                    hovertemplate='%{y}, ' + str(comp) + ': %{customdata}<extra></extra>')
    texto = [f"{fmt(v)}  ({d['Variacao'].iloc[i]})" if tem else fmt(v) for i, v in enumerate(d['Valor'])]
    fig.add_bar(y=d['Produto'], x=d['Valor'], orientation='h', name=str(ano), marker_color=COR_ANO, text=texto,
                textposition='outside', cliponaxis=False, hovertemplate='%{y}, ' + str(ano) + ': %{text}<extra></extra>')
    fig.update_layout(barmode='group', bargap=0.25, margin=dict(t=60 if tem else 20, l=10, r=190 if tem else 80, b=10), height=440,
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=FONTE, separators=",.",
                      showlegend=tem, legend=dict(orientation='h', y=1.01, yanchor='bottom', x=0, traceorder='reversed'),
                      yaxis=dict(automargin=True), xaxis=dict(title=titulo_x, showgrid=False, showticklabels=False))
    if log:
        fig.update_xaxes(type='log')
    return fig


def fig_linhas(df, produtos, titulo_y, dinheiro):
    fig = go.Figure()
    anos = sorted(int(a) for a in df['Ano'].unique())
    for i, prod in enumerate(produtos or []):
        s = df[df['Produto'] == prod].set_index('Ano')['Valor'].reindex(anos)
        fig.add_scatter(x=anos, y=s / 1e6 if dinheiro else s, name=prod, mode='lines+markers',
                        line=dict(color=CORES_LINHA[i % len(CORES_LINHA)], width=2.5), marker=dict(size=7),
                        customdata=[(reais(v) if dinheiro else br(v)) if pd.notna(v) else '' for v in s],
                        hovertemplate='%{customdata}<extra>' + prod + '</extra>')
    fig.update_layout(margin=dict(t=20, l=10, r=20, b=10), height=380, paper_bgcolor='rgba(0,0,0,0)',
                      plot_bgcolor='rgba(0,0,0,0)', font=FONTE, separators=",.", hovermode='x unified',
                      showlegend=len(produtos or []) > 1, legend=dict(orientation='h', y=-0.15),
                      xaxis=dict(tickmode='array', tickvals=anos, showgrid=False),
                      yaxis=dict(title=titulo_y, rangemode='tozero', tickformat=',.0f', gridcolor='rgba(148,163,184,0.25)', automargin=True))
    return fig


def cabecalho(titulo, sub, icone, cor):
    return html.Div(className="border-b border-surface-variant pb-4 flex justify-between items-center mb-4", children=[
        html.Div([html.H2(titulo, className="text-lg font-bold text-primary"),
                  html.P(sub, className="text-xs text-on-surface-variant mt-0.5")]),
        html.Span(icone, className=f"material-symbols-outlined {cor} p-2 rounded-lg")])


VERDE = "text-emerald-800 bg-emerald-100 dark:text-emerald-300 dark:bg-emerald-950"
AZUL = "text-blue-800 bg-blue-100 dark:text-blue-300 dark:bg-blue-950"
AREA = "flex-1 relative bg-surface-container-low/30 rounded-lg p-2 mb-4"

layout = html.Div(className="w-full p-6 md:p-8 bg-background font-public-sans", children=[
    html.Div(className="mb-8 flex flex-col md:flex-row md:items-end justify-between gap-4", children=[
        html.Div([
            html.H1("Produção Agrícola e Pecuária (IBGE)", className="text-2xl md:text-3xl font-bold text-primary tracking-tight"),
            html.P("Valor de produção das culturas (PAM) e efetivo de rebanhos (PPM) do Distrito Federal, por ano.", className="text-sm md:text-base text-on-surface-variant mt-2")
        ]),
        html.Div(className="flex items-center gap-2 text-sm text-on-surface-variant font-data-tabular shrink-0", children=[
            html.Span("calendar_today", className="material-symbols-outlined text-[18px] text-emerald-700 dark:text-emerald-400"),
            html.Span(f"Fonte: IBGE/PAM e PPM {PERIODO}")
        ])
    ]),

    html.Div(className="w-full bg-surface-container-lowest border border-outline-variant rounded-xl p-card-padding mb-6 flex flex-wrap items-center gap-6 shadow-sm", children=[
        html.Div(className="flex items-center gap-4", children=[
            html.Label("Ano:", className=ROTULO),
            html.Div(className="w-32", children=dcc.Dropdown(id='ibge-ano', options=[{'label': str(a), 'value': a} for a in ANOS],
                                                            value=ANO, clearable=False, className="font-public-sans text-sm"))]),
        html.Div(className="flex items-center gap-4", children=[
            html.Label("Comparar com:", className=ROTULO),
            html.Div(className="w-40", children=dcc.Dropdown(
                id='ibge-comp', options=[{'label': 'Não comparar', 'value': 'NENHUM'}] + [{'label': str(a), 'value': a} for a in ANOS],
                value=ANOS[1] if len(ANOS) > 1 else 'NENHUM', clearable=False, className="font-public-sans text-sm"))]),
        html.Div(id='ibge-resumo', className="w-full text-sm text-on-surface-variant"),
    ]),

    html.Div(className="grid grid-cols-1 xl:grid-cols-2 gap-6 w-full mb-6", children=[
        html.Div(className=CARTAO, children=[
            cabecalho("Top 10 Culturas por Valor de Produção", "Lavouras com maior valor no ano escolhido, em R$.", "local_florist", VERDE),
            html.Div(className=AREA, children=dcc.Graph(id='ibge-fig-agri')),
            render_chart_footer(source="IBGE / PAM", ref_date=PERIODO, note="Valores correntes, sem correção pela inflação.", download_id="btn-download-ibge-agri")]),
        html.Div(className=CARTAO, children=[
            cabecalho("Efetivo de Animais", "Cabeças por tipo de rebanho (escala logarítmica).", "cruelty_free", AZUL),
            html.Div(className=AREA, children=dcc.Graph(id='ibge-fig-pec')),
            render_chart_footer(source="IBGE / PPM", ref_date=PERIODO, note="Galináceos e suínos: total do rebanho.", download_id="btn-download-ibge-pec")]),
    ]),

    html.Div(className="grid grid-cols-1 xl:grid-cols-2 gap-6 w-full pb-12", children=[
        html.Div(className=CARTAO, children=[
            cabecalho("Evolução das Culturas", f"Valor de produção por ano, {PERIODO}. Escolha até 8 culturas.", "show_chart", VERDE),
            dcc.Dropdown(id='ibge-prod', options=PRODUTOS, value=PADRAO_AGRI, multi=True, labels={'selected_count': '{num_selected} selecionadas'}, className="font-public-sans text-sm mb-3"),
            html.Div(className=AREA, children=dcc.Graph(id='ibge-linha-agri')),
            render_chart_footer(source="IBGE / PAM", ref_date=PERIODO, note="Valores correntes. Ano sem ponto: sem valor publicado.", download_id="btn-download-ibge-serie-agri")]),
        html.Div(className=CARTAO, children=[
            cabecalho("Evolução dos Rebanhos", f"Cabeças por ano, {PERIODO}. Um rebanho por vez, porque as escalas são muito diferentes.", "show_chart", AZUL),
            dcc.Dropdown(id='ibge-reb', options=REBANHOS, value=PADRAO_PEC, clearable=False, className="font-public-sans text-sm mb-3"),
            html.Div(className=AREA, children=dcc.Graph(id='ibge-linha-pec')),
            render_chart_footer(source="IBGE / PPM", ref_date=PERIODO, note="Pesquisa da Pecuária Municipal.", download_id="btn-download-ibge-serie-pec")]),
    ]),
])


def resumo(ano, comp):
    total = df_agri.loc[df_agri['Ano'] == int(ano), 'Valor'].sum()
    partes = [html.Span([html.Strong(f"Valor total das lavouras em {ano}: "), reais(total), "."])]
    if _tem_comp(ano, comp):
        novo, velho = total_comparavel_pam(df_agri, int(ano), int(comp))
        if velho:
            if not all(comparavel_pam(c, int(ano), int(comp)) for c in df_agri['Codigo'].unique()):
                partes.append(html.Span([f" Variação sobre {comp}, só com os produtos pesquisados nos dois anos: ", html.Strong(pct(novo, velho)), "."]))
                partes.append(html.P("Em 2025 o IBGE mudou a lista de produtos da PAM. Morango, pimentão e milho verde passaram a ser pesquisados, e ervilha em grão saiu. "
                                     "Nesses casos a falta de valor não significa produção zero.", className="mt-1 text-xs"))
            else:
                partes.append(html.Span([f" Variação sobre {comp}: ", html.Strong(pct(novo, velho)), "."]))
    return partes


@callback(Output('ibge-fig-agri', 'figure'), Output('ibge-fig-pec', 'figure'), Output('ibge-resumo', 'children'),
          Input('ibge-ano', 'value'), Input('ibge-comp', 'value'))
def atualizar_ranking(ano, comp):
    return (fig_ranking(ranking(df_agri, ano, comp, top=10), ano, comp, reais, "Valor de produção"),
            fig_ranking(ranking(df_pec, ano, comp, agricultura=False), ano, comp, br, "Cabeças (escala log)", log=True),
            resumo(ano, comp))


@callback(Output('ibge-linha-agri', 'figure'), Input('ibge-prod', 'value'))
def atualizar_linha_agri(produtos):
    return fig_linhas(df_agri, (produtos or [])[:8], "R$ milhões", True)


@callback(Output('ibge-linha-pec', 'figure'), Input('ibge-reb', 'value'))
def atualizar_linha_pec(rebanho):
    return fig_linhas(df_pec, [rebanho] if rebanho else [], "Cabeças", False)


def _csv_ranking(df, ano, comp, nome, agricultura):
    d = ranking(df, ano, comp, agricultura=agricultura).drop(columns='Codigo')
    d = d.rename(columns={'Valor': f'Valor {ano}', 'Comparacao': f'Valor {comp}', 'Variacao': 'Variação'})
    return dcc.send_data_frame(d.to_csv, f"ibge_{nome}_{ano}.csv", index=False)


@callback(Output("dcc-btn-download-ibge-agri", "data"), Input("btn-download-ibge-agri", "n_clicks"),
          State('ibge-ano', 'value'), State('ibge-comp', 'value'), prevent_initial_call=True)
def baixar_agri(_, ano, comp):
    return _csv_ranking(df_agri, ano, comp, 'agricultura', True)


@callback(Output("dcc-btn-download-ibge-pec", "data"), Input("btn-download-ibge-pec", "n_clicks"),
          State('ibge-ano', 'value'), State('ibge-comp', 'value'), prevent_initial_call=True)
def baixar_pec(_, ano, comp):
    return _csv_ranking(df_pec, ano, comp, 'pecuaria', False)


@callback(Output("dcc-btn-download-ibge-serie-agri", "data"), Input("btn-download-ibge-serie-agri", "n_clicks"), prevent_initial_call=True)
def baixar_serie_agri(_):
    return dcc.send_data_frame(df_agri.drop(columns='Codigo').to_csv, "ibge_agricultura_serie.csv", index=False)


@callback(Output("dcc-btn-download-ibge-serie-pec", "data"), Input("btn-download-ibge-serie-pec", "n_clicks"), prevent_initial_call=True)
def baixar_serie_pec(_):
    return dcc.send_data_frame(df_pec.drop(columns='Codigo').to_csv, "ibge_pecuaria_serie.csv", index=False)
