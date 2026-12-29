"""CNPO (MAPA): lista de entidades certificadoras/OPAC/OCS e produtores orgânicos, recorte DF.

O arquivo do mês (`cnpo-mapa-DD-MM-AAAA.xlsx`) fica na página do CNPO. Os meses anteriores ficam na página
"Histórico do CNPO por ano", em um zip por semestre. O coletor pega o arquivo do mês e, se houver meses
faltando na base, busca só esses meses no histórico.

Só ficam as colunas abaixo. Nome do produtor, CPF/CNPJ e contato são descartados na leitura.
"""
import io
import os
import re
import zipfile

import pandas as pd

from .comum import ErroColeta, baixar_bytes, gravar_manifesto, ler_parquet, salvar_parquet, sessao

PAGINA = "https://www.gov.br/agricultura/pt-br/assuntos/sustentabilidade/organicos/cadastro-nacional-de-produtores-organicos-cnpo"
PAGINA_HISTORICO = PAGINA + "/historico-do-cnpo-por-ano"
ARQUIVO = "Dados_CNPO_DF_Final.parquet"
COLUNAS = ["TIPO DE ENTIDADE", "ENTIDADE", "PAIS", "UF", "CIDADE", "SITUAÇÃO", "ESCOPO", "ATIVIDADES",
           "MÊS_REFERÊNCIA", "ANO_REFERÊNCIA"]
_PADRAO_LINK = re.compile(r'href="([^"]*cnpo[-_]mapa[-_](\d{2})[-_](\d{2})[-_](\d{4})\.xlsx)"', re.I)
_PADRAO_NOME = re.compile(r"(\d{2})[-_.](\d{2})[-_.](\d{4})")
_PADRAO_MES_ZIP = re.compile(r"(?<!\d)(?:\d{2}[-_. ])?(\d{2})[-_. ](\d{4})(?!\d)")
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


def _meses(hist):
    if hist is None or hist.empty:
        return set()
    return set(zip(hist["ANO_REFERÊNCIA"].astype(int), hist["MÊS_REFERÊNCIA"].astype(int)))


def meses_faltantes(hist, ate):
    """Meses sem retrato entre o primeiro mês da base e `ate` (ano, mês), inclusive."""
    tem = _meses(hist)
    if not tem:
        return []
    a, m = min(tem)
    falta = []
    while (a, m) <= ate:
        if (a, m) not in tem:
            falta.append((a, m))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return falta


def ler_zip(conteudo, procurados):
    """{(ano, mes): DataFrame} dos xlsx de um zip semestral cujo mês está em `procurados`."""
    achados = {}
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for nome in sorted(z.namelist()):
            m = _PADRAO_MES_ZIP.search(nome.rsplit("/", 1)[-1])
            if not nome.lower().endswith(".xlsx") or not m:
                continue
            chave = (int(m.group(2)), int(m.group(1)))
            if chave in procurados:
                achados[chave] = tratar(z.read(nome), *chave)
    return achados


def _baixar_zip(url, sess):
    """Alguns links da página apontam para a pasta antiga (/historico/), que dá 404; tenta a atual também."""
    erro = None
    for u in dict.fromkeys([url, url.replace("/historico/", "/historico-do-cnpo-por-ano/")]):
        try:
            conteudo = baixar_bytes(u, sess)
            if conteudo[:2] == b"PK":
                return conteudo
        except Exception as e:
            erro = e
    raise ErroColeta(f"CNPO: zip do histórico indisponível {url} ({erro})")


def do_historico(faltam, sess):
    """Busca no histórico oficial os meses pedidos. Zip com problema não impede os demais."""
    achados, faltam = {}, set(faltam)
    indice = sess.get(PAGINA_HISTORICO, timeout=60).text
    paginas = set(re.findall(r'href="([^"]*/historico-do-cnpo-por-ano/[^"/]*\d{4}[^"/]*)"', indice))
    for ano in sorted({a for a, _ in faltam}):
        for pagina in sorted(p for p in paginas if str(ano) in p.rsplit("/", 1)[-1]):
            html = sess.get(pagina, timeout=60).text
            for url in sorted(set(re.findall(r'href="([^"]*\.zip(?:/@@download/file)?)"', html))):
                restam = {c for c in faltam - set(achados) if c[0] == ano}
                if not restam:
                    break
                try:
                    achados.update(ler_zip(_baixar_zip(url, sess), restam))
                except Exception as e:
                    print(f"[cnpo] histórico: {e}")
    return achados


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
    faltam = meses_faltantes(hist, (a, m))
    if faltam:
        try:
            for (fa, fm), df in sorted(do_historico(faltam, sess).items()):
                if len(df) < 50:
                    print(f"[cnpo] histórico {fm:02d}/{fa}: só {len(df)} linhas de DF; descartado")
                    continue
                hist = _incorporar(hist, df, fa, fm)
                novos.append(f"histórico {fm:02d}/{fa}")
        except Exception as e:  # o histórico é complementar: não derruba o mês corrente
            print(f"[cnpo] histórico indisponível: {e}")
        faltam = meses_faltantes(hist, (a, m))
    if novos:
        if hist is None or hist.empty:
            raise ErroColeta("CNPO: histórico vazio")
        salvar_parquet(hist, caminho)
    ref = f"{int(hist['ANO_REFERÊNCIA'].max())}-{int(hist.loc[hist['ANO_REFERÊNCIA'] == hist['ANO_REFERÊNCIA'].max(), 'MÊS_REFERÊNCIA'].max()):02d}"
    meses = hist[["ANO_REFERÊNCIA", "MÊS_REFERÊNCIA"]].drop_duplicates()
    gravar_manifesto(destino, "cnpo", ultima_referencia=ref, arquivo_mais_recente_na_fonte=url.rsplit("/", 1)[-1],
                     meses_no_historico=int(len(meses)), linhas=int(len(hist)), incorporados=novos,
                     meses_faltantes=[f"{x}-{y:02d}" for x, y in faltam])
    return {"fonte": "cnpo", "novos": novos, "ultima_referencia": ref, "linhas": int(len(hist)),
            "meses_faltantes": [f"{x}-{y:02d}" for x, y in faltam]}
