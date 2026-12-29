"""Crédito Rural (BCB, Matriz de Dados do Crédito Rural / SICOR): contratos do DF por ano, IF e atividade.

Fonte: API OData do Banco Central, recurso `SegmentoIFRegiaoUF`, filtro `nomeUF eq 'DF'`. O BCB revisa os
valores de anos já fechados (contratos registrados depois), por isso a base é refeita por inteiro a cada
execução. O formato de saída é o de `Matriz_Credito_Rural_DF_2017_2025.parquet` (19 colunas, um registro
por ano x instituição x atividade); em 2017-2021 e 2023 os valores batem centavo a centavo com a
exportação manual do relatório.
"""
import os

import pandas as pd

from .comum import ErroColeta, gravar_manifesto, ler_parquet, salvar_parquet, sessao

URL = "https://olinda.bcb.gov.br/olinda/servico/SICOR/versao/v2/odata/SegmentoIFRegiaoUF"
ARQUIVO = "Matriz_Credito_Rural_DF.parquet"
ARQUIVO_LEGADO = "Matriz_Credito_Rural_DF_2017_2025.parquet"
ANO_INICIAL = 2017
_VALORES = {"QtdCusteio": "QTDCUSTEIO", "VlCusteio": "VLCUSTEIO", "QtdInvestimento": "QTDINVESTIMENTO",
            "VlInvestimento": "VLINVESTIMENTO", "QtdComercializacao": "QTDCOMERCIALIZACAO",
            "VlComercializacao": "VLCOMERCIALIZACAO", "QtdIndustrializacao": "QTDINDUSTRIALIZACAO",
            "VlIndustrializacao": "VLINDUSTRIALIZACAO", "AreaCusteio": "AreaCusteio",
            "AreaInvestimento": "AreaInvestimento"}
COLUNAS = ["Ano", "NOMESEGMENTOCATEGORIA", "NOMEIF", "NOMEREGIAO", "TIPOBENEFICIARIO1", "ATIVIDADE",
           "AreaCusteio", "QTDCUSTEIO", "VLCUSTEIO", "AreaInvestimento", "QTDINVESTIMENTO", "VLINVESTIMENTO",
           "QTDCOMERCIALIZACAO", "VLCOMERCIALIZACAO", "QTDINDUSTRIALIZACAO", "VLINDUSTRIALIZACAO",
           "AREATOTAL", "QTDTOTAL", "VALORTOTAL"]


def rotulo_segmento(categoria, nome_segmento):
    """Rótulo do relatório do BCB a partir do código de categoria e do nome do segmento da API."""
    n = str(nome_segmento).upper()
    if "COOPERATIVA DE CRÉDITO" in n:
        return "COOPERATIVA DE CRÉDITO"
    if "COOPERATIVO" in n:
        return "BANCO COOPERATIVO"
    if "SOCIEDADE DE CRÉDITO" in n:
        return "SOCIEDADE DE CRÉDITO, FINANCIAMENTO E INVESTIMENTO"
    return "BANCO PÚBLICO" if str(categoria) in ("1", "2") else "BANCO PRIVADO"


def tratar(registros):
    d = pd.DataFrame(registros)
    if d.empty:
        raise ErroColeta("MCDR: a API devolveu zero registros do DF")
    faltam = [c for c in list(_VALORES) + ["AnoEmissao", "nomeIF", "nomeSegmento", "Categoria", "Atividade", "nomeRegiao", "nomeUF"] if c not in d]
    if faltam:
        raise ErroColeta(f"MCDR: campos ausentes na API {faltam}")
    d["Ano"] = d["AnoEmissao"].astype(int)
    d = d[d["Ano"] >= ANO_INICIAL].copy()
    d["NOMESEGMENTOCATEGORIA"] = [rotulo_segmento(c, s) for c, s in zip(d["Categoria"], d["nomeSegmento"])]
    d["ATIVIDADE"] = d["Atividade"].map({"1": "Agrícola", "2": "Pecuária"}).fillna(d["Atividade"].astype(str))
    d["NOMEIF"], d["NOMEREGIAO"], d["TIPOBENEFICIARIO1"] = d["nomeIF"], d["nomeRegiao"], d["nomeUF"]
    for c in _VALORES:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0)
    chave = ["Ano", "NOMESEGMENTOCATEGORIA", "NOMEIF", "NOMEREGIAO", "TIPOBENEFICIARIO1", "ATIVIDADE"]
    g = d.groupby(chave, as_index=False)[list(_VALORES)].sum().rename(columns=_VALORES)
    g["AREATOTAL"] = g["AreaCusteio"] + g["AreaInvestimento"]
    g["QTDTOTAL"] = g[["QTDCUSTEIO", "QTDINVESTIMENTO", "QTDCOMERCIALIZACAO", "QTDINDUSTRIALIZACAO"]].sum(axis=1)
    g["VALORTOTAL"] = g[["VLCUSTEIO", "VLINVESTIMENTO", "VLCOMERCIALIZACAO", "VLINDUSTRIALIZACAO"]].sum(axis=1)
    for c in ("AreaCusteio", "VLCUSTEIO", "AreaInvestimento", "VLINVESTIMENTO", "VLCOMERCIALIZACAO",
              "VLINDUSTRIALIZACAO", "AREATOTAL", "VALORTOTAL"):
        g[c] = g[c].round(2)
    return g[COLUNAS].sort_values(["Ano", "NOMEIF", "ATIVIDADE"]).reset_index(drop=True), d


def baixar(sess=None):
    sess = sess or sessao()
    # `$` literal: a API recusa o parâmetro com `%24`.
    r = sess.get(f"{URL}?$format=json&$top=200000&$filter=nomeUF%20eq%20%27DF%27", timeout=300)
    r.raise_for_status()
    return r.json().get("value", [])


def atualizar(destino, sess=None):
    novo, bruto = tratar(baixar(sess))
    anterior = ler_parquet(os.path.join(destino, ARQUIVO))
    if anterior is None:
        anterior = ler_parquet(os.path.join(destino, ARQUIVO_LEGADO))
    if anterior is not None:
        # trava de segurança: a base nunca deve encolher de forma relevante nem perder anos
        if not set(anterior["Ano"].astype(int)) <= set(novo["Ano"]):
            raise ErroColeta("MCDR: a API deixou de trazer anos que já estavam na base; mantendo a base anterior")
        if len(novo) < 0.9 * len(anterior):
            raise ErroColeta(f"MCDR: {len(novo)} linhas contra {len(anterior)} na base; mantendo a anterior")
    salvar_parquet(novo, os.path.join(destino, ARQUIVO))
    ult = bruto.loc[bruto["Ano"] == bruto["Ano"].max(), "MesEmissao"].astype(int).max()
    gravar_manifesto(destino, "mcdr", ultima_referencia=f"{int(bruto['Ano'].max())}-{int(ult):02d}",
                     ano_parcial=int(bruto["Ano"].max()) if int(ult) < 12 else None,
                     linhas=int(len(novo)), anos=[int(a) for a in sorted(novo["Ano"].unique())])
    return {"fonte": "mcdr", "linhas": int(len(novo)), "ultima_referencia": f"{int(bruto['Ano'].max())}-{int(ult):02d}"}
