"""CNPO (MAPA): lista de entidades certificadoras/OPAC/OCS e produtores orgânicos, recorte DF.

O MAPA publica só o arquivo mais recente (`cnpo-mapa-DD-MM-AAAA.xlsx`) na página do CNPO; o histórico
do app é construído guardando um retrato por mês. Por isso a coleta precisa rodar todo mês: um mês
que não for coletado não volta a ser baixável.

Só ficam as colunas abaixo. Nome do produtor, CPF/CNPJ e contato são descartados na leitura.
"""
import io
import os
import re
import unicodedata

import pandas as pd

from .comum import ErroColeta, baixar_bytes, gravar_manifesto, ler_parquet, salvar_parquet, sessao

PAGINA = "https://www.gov.br/agricultura/pt-br/assuntos/sustentabilidade/organicos/cadastro-nacional-de-produtores-organicos-cnpo"
ARQUIVO = "Dados_CNPO_DF_Final.parquet"
COLUNAS = ["TIPO DE ENTIDADE", "ENTIDADE", "PAIS", "UF", "CIDADE", "SITUAÇÃO", "ESCOPO", "ATIVIDADES",
           "MÊS_REFERÊNCIA", "ANO_REFERÊNCIA"]
_PADRAO_LINK = re.compile(r'href="([^"]*cnpo[-_]mapa[-_](\d{2})[-_](\d{2})[-_](\d{4})\.xlsx)"', re.I)
_PADRAO_NOME = re.compile(r"(\d{2})[-_.](\d{2})[-_.](\d{4})")
_SINONIMOS = {"PAÍS": "PAIS", "SITUACAO": "SITUAÇÃO", "SITUACAO CNPO": "SITUAÇÃO", "SITUAÇÃO CNPO": "SITUAÇÃO"}


def _norm_col(c):
    c = re.sub(r"\s+", " ", str(c).upper().replace("\n", " ").strip())
    return _SINONIMOS.get(c, c)


def listar(html):
    """[(data 'AAAA-MM-DD', url)] dos arquivos mensais linkados na página, do mais novo ao mais antigo."""
    achados = {}
    for url, d, m, a in _PADRAO_LINK.findall(html):
        if url.startswith("/"):
            url = "https://www.gov.br" + url
        achados[f"{a}-{m}-{d}"] = url
    return sorted(achados.items(), reverse=True)


def tratar(origem, ano, mes):
    """Lê o xlsx (caminho ou bytes), acha o cabeçalho (linha com 'UF'), filtra DF e devolve o recorte padrão."""
    bruto = pd.read_excel(io.BytesIO(origem) if isinstance(origem, bytes) else origem, header=None)
    linha = next((i for i in range(min(15, len(bruto)))
                  if "UF" in [_norm_col(v) for v in bruto.iloc[i].values]), None)
    if linha is None:
        raise ErroColeta("CNPO: cabeçalho com 'UF' não encontrado (layout mudou?)")
    df = bruto.iloc[linha + 1:].copy()
    df.columns = [_norm_col(v) for v in bruto.iloc[linha].values]
    df = df.loc[:, ~pd.Index(df.columns).duplicated(keep="first")]
    faltam = [c for c in COLUNAS[:8] if c not in df.columns]
    if faltam:
        raise ErroColeta(f"CNPO: colunas ausentes {faltam}")
    df = df[df["UF"].astype(str).str.strip().str.upper() == "DF"][COLUNAS[:8]].copy()
    df["MÊS_REFERÊNCIA"] = int(mes)
    df["ANO_REFERÊNCIA"] = int(ano)
    df["UF"] = "DF"
    return df.reset_index(drop=True)


def _data_do_nome(nome):
    m = _PADRAO_NOME.search(os.path.basename(nome))
    if not m:
        raise ErroColeta(f"CNPO: sem data (DD-MM-AAAA) no nome {nome}")
    d, mes, a = m.groups()
    return int(a), int(mes), int(d)


def _incorporar(atual, novo, ano, mes):
    """Substitui o mês (ano, mes) no histórico pelo novo retrato."""
    if atual is not None and len(atual):
        atual = atual[~((atual["ANO_REFERÊNCIA"].astype(int) == ano) & (atual["MÊS_REFERÊNCIA"].astype(int) == mes))]
        novo = pd.concat([atual, novo], ignore_index=True)
    return novo.sort_values(["ANO_REFERÊNCIA", "MÊS_REFERÊNCIA"], kind="stable").reset_index(drop=True)


def atualizar(destino, arquivos_locais=(), sess=None):
    """Baixa o retrato mais recente (se o mês ainda não está no histórico) e incorpora arquivos locais, se houver."""
    caminho = os.path.join(destino, ARQUIVO)
    hist = ler_parquet(caminho)
    sess = sess or sessao()
    novos = []
    for arq in arquivos_locais:
        a, m, _ = _data_do_nome(arq)
        hist = _incorporar(hist, tratar(arq, a, m), a, m)
        novos.append(os.path.basename(arq))
    html = sess.get(PAGINA, timeout=60).text
    links = listar(html)
    if not links:
        raise ErroColeta("CNPO: nenhum arquivo cnpo-mapa-DD-MM-AAAA.xlsx na página (mudou?)")
    data, url = links[0]
    a, m = int(data[:4]), int(data[5:7])
    ja = hist is not None and ((hist["ANO_REFERÊNCIA"].astype(int) == a) & (hist["MÊS_REFERÊNCIA"].astype(int) == m)).any()
    if not ja:
        df = tratar(baixar_bytes(url, sess), a, m)
        if len(df) < 50:
            raise ErroColeta(f"CNPO: só {len(df)} linhas de DF em {url}; descartado")
        hist = _incorporar(hist, df, a, m)
        novos.append(url.rsplit("/", 1)[-1])
    if novos:
        if hist is None or hist.empty:
            raise ErroColeta("CNPO: histórico vazio")
        salvar_parquet(hist, caminho)
    ref = f"{int(hist['ANO_REFERÊNCIA'].max())}-{int(hist.loc[hist['ANO_REFERÊNCIA'] == hist['ANO_REFERÊNCIA'].max(), 'MÊS_REFERÊNCIA'].max()):02d}"
    meses = hist[["ANO_REFERÊNCIA", "MÊS_REFERÊNCIA"]].drop_duplicates()
    gravar_manifesto(destino, "cnpo", ultima_referencia=ref, arquivo_mais_recente_na_fonte=url.rsplit("/", 1)[-1],
                     meses_no_historico=int(len(meses)), linhas=int(len(hist)), incorporados=novos)
    return {"fonte": "cnpo", "novos": novos, "ultima_referencia": ref, "linhas": int(len(hist))}
