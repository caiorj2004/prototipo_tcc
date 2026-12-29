"""IBGE: Produção Agrícola Municipal (PAM, SIDRA 5457) e Pesquisa da Pecuária Municipal (PPM, SIDRA 3939), DF.

PAM: valor da produção (variável 215, mil reais) por produto. PPM: efetivo dos rebanhos (variável 105,
cabeças) por tipo de rebanho. Os dois saem em formato longo (uma linha por ano e produto), a partir de 2017,
sem renomear nada: o app é que escolhe o ano mais recente e os rótulos (`data_pipeline_2024.py`).
Ambas as pesquisas são anuais; o IBGE costuma divulgar o ano fechado em setembro/outubro do ano seguinte.
"""
import os

import pandas as pd

from .comum import ErroColeta, gravar_manifesto, ler_parquet, salvar_parquet, sessao

API = "https://apisidra.ibge.gov.br/values"
UF_DF = "53"
ANO_INICIAL = 2017
FONTES = {
    "pam": dict(arquivo="ibge_pam_valor_producao_DF.parquet", tabela=5457, variavel=215, classif="c782",
                esperado_min=25, extra=f"/p/all"),
    "ppm": dict(arquivo="ibge_ppm_rebanhos_DF.parquet", tabela=3939, variavel=105, classif="c79",
                esperado_min=8, extra="/p/all"),
}


def _url(f):
    return f"{API}/t/{f['tabela']}/n3/{UF_DF}/v/{f['variavel']}{f['extra']}/{f['classif']}/all?formato=json"


def tratar(registros, nome):
    """SIDRA (lista de dicts com a linha de cabeçalho na frente) -> DataFrame longo ano/produto/valor."""
    if not registros or len(registros) < 2:
        raise ErroColeta(f"IBGE {nome}: SIDRA devolveu resposta vazia")
    d = pd.DataFrame(registros[1:])
    cols = {"D3N": "Ano", "D4C": "Codigo", "D4N": "Produto", "V": "Valor", "MN": "Unidade"}
    if not set(cols) <= set(d.columns):
        raise ErroColeta(f"IBGE {nome}: colunas inesperadas do SIDRA: {sorted(d.columns)}")
    d = d[list(cols)].rename(columns=cols)
    d["Ano"] = d["Ano"].astype(int)
    d["Valor"] = pd.to_numeric(d["Valor"], errors="coerce")  # '-', '..', '...', 'X' viram NaN
    d = d[(d["Ano"] >= ANO_INICIAL) & d["Valor"].notna()].copy()
    if nome == "pam":  # mil reais -> reais
        d["Valor"] = d["Valor"] * 1000
        d["Unidade"] = "Reais"
    d["Codigo"] = d["Codigo"].astype(str)
    return d.sort_values(["Ano", "Valor"], ascending=[True, False]).reset_index(drop=True)


def atualizar(destino, sess=None, fontes=("pam", "ppm")):
    sess = sess or sessao()
    saida = {"fonte": "ibge"}
    info = {}
    for nome in fontes:
        f = FONTES[nome]
        r = sess.get(_url(f), timeout=180)
        r.raise_for_status()
        novo = tratar(r.json(), nome)
        ano = int(novo["Ano"].max())
        if (novo["Ano"] == ano).sum() < f["esperado_min"]:
            raise ErroColeta(f"IBGE {nome}: só {(novo['Ano'] == ano).sum()} itens em {ano}; descartado")
        anterior = ler_parquet(os.path.join(destino, f["arquivo"]))
        if anterior is not None and int(anterior["Ano"].max()) > ano:
            raise ErroColeta(f"IBGE {nome}: a fonte regrediu de {int(anterior['Ano'].max())} para {ano}")
        salvar_parquet(novo, os.path.join(destino, f["arquivo"]))
        info[f"{nome}_ano"] = ano
        saida[f"{nome}_ano"] = ano
    gravar_manifesto(destino, "ibge", ultima_referencia=str(max(info.values())), **info)
    return saida
