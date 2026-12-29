"""CAF (MDA): relatório mensal do Cadastro Nacional da Agricultura Familiar, recorte DF.

Os arquivos têm nomes irregulares (`20260202RelatrioMensal1.xlsx`, `transparencia/2026/AGOSTO2026.xlsx`...),
então a data vem da própria planilha (célula "Extraído em: DD/MM/AAAA" da aba GERAL). Convenção do app:
o mês de referência é o mês anterior à extração (arquivo extraído em 02/02/2026 = posição de 01/2026).

Cada aba tem uma ou mais tabelas lado a lado, separadas por colunas vazias. Aqui elas são detectadas
por colunas vazias (como no tratamento manual original) e só as tabelas usadas pelo app são mantidas.
Arquivos anteriores a ago/2025 têm outro layout (sem aba GERAL) e são ignorados.
"""
import io
import os
import re
import unicodedata
import warnings

import pandas as pd

from .comum import ErroColeta, baixar_bytes, gravar_manifesto, ler_parquet, salvar_parquet, sessao

PAGINA = "https://www.gov.br/mda/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/cadastro-nacional-da-agricultura-familiar/transparencia"
BASE = PAGINA.rsplit("/transparencia", 1)[0]

# (aba, posição do bloco) -> nome da tabela. Os nomes viram `caf_sheet_<nome>.parquet` (formato que o app lê).
TABELAS = {
    ("GERAL", 0): "LOCALIDADE AREA PF",
    ("GERAL", 1): "LOCALIDADE AREA PJ",
    ("GERAL", 2): "RESUMO UF",
    ("GERAL", 3): "RESUMO - REGIÃO",
    ("CARACTERIZACAO", 0): "CAF - CARACTERIZAÇÃO DA UFPA",
    ("ATIVIDADE", 0): "CAF - ATIVIDADE PRINCIPAL",
    ("GENERO E JOVENS", 0): "CAF GENERO",
    ("GENERO E JOVENS", 1): "CAF JOVENS",
    ("PESSOA JURIDICA", 0): "CAF JURÍDICO",
    ("ENTIDADE EMISSORA", 0): "ENTIDADES EMISSORAS",
    ("RENDA", 0): "RENDA QUANTIDADE",
    ("RENDA", 1): "RENDA VALOR",
}
LINHA_CABECALHO = {"PESSOA JURIDICA": 4}  # as demais abas começam a procurar na linha 3
_DROP = {"SEM_NOME"}


def nome_arquivo(tabela):
    return "caf_sheet_" + tabela.strip().replace(" ", "_").lower() + ".parquet"


def _norm(txt):
    if pd.isna(txt):
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(txt)).upper().replace("\n", " ").replace("\r", " ")).strip()


def listar(html):
    """URLs .xlsx do relatório mensal na página de transparência (sem duplicatas)."""
    urls = []
    for u in re.findall(r'href="([^"]+\.xlsx)"', html, flags=re.I):
        if u.startswith("/"):
            u = "https://www.gov.br" + u
        if u.startswith(BASE) and u not in urls:
            urls.append(u)
    return urls


def data_extracao(xls):
    """Data (date) da célula 'Extraído em: DD/MM/AAAA' da aba GERAL; None se a aba não existir (layout antigo)."""
    if "GERAL" not in xls.sheet_names:
        return None
    topo = pd.read_excel(xls, sheet_name="GERAL", header=None, nrows=3)
    for v in topo.values.ravel():
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})", str(v)) if "xtra" in str(v) else None
        if m:
            d, mes, a = map(int, m.groups())
            return pd.Timestamp(year=a, month=mes, day=d).date()
    raise ErroColeta("CAF: aba GERAL sem 'Extraído em' (layout mudou?)")


def referencia(extracao):
    """Mês anterior à extração -> (ano, mes)."""
    a, m = extracao.year, extracao.month - 1
    return (a - 1, 12) if m == 0 else (a, m)


def _blocos(bruto):
    com_dado = [bool(bruto[c].notna().any()) for c in bruto.columns]
    blocos, ini = [], None
    for i, ok in enumerate(com_dado):
        if ok and ini is None:
            ini = i
        elif not ok and ini is not None:
            blocos.append((ini, i - 1))
            ini = None
    if ini is not None:
        blocos.append((ini, len(com_dado) - 1))
    return blocos


def _tabela_do_bloco(bloco, aba):
    base = LINHA_CABECALHO.get(aba, 3)
    lin = next((i for i in range(base, min(base + 5, len(bloco))) if bloco.iloc[i].notna().sum() >= 2), base)
    nomes = []
    for i, h in enumerate(bloco.iloc[lin].tolist()):
        n = _norm(h)
        nomes.append(n if n else f"SEM_NOME_{i}")
    df = bloco.iloc[lin + 1:].copy()
    df.columns = nomes
    df = df.loc[:, ~pd.Series(df.columns).str.startswith("SEM_NOME").values]
    df = df.dropna(axis=1, how="all").dropna(how="all")
    df = df[df.notna().sum(axis=1) >= 2]
    dup = pd.Series(df.columns)
    for nome in dup[dup.duplicated()].unique():
        idx = dup[dup == nome].index
        dup[idx] = [nome if k == 0 else f"{nome}_{k}" for k in range(len(idx))]
    df.columns = dup.values
    if "UF" in df.columns:
        df = df[df["UF"].astype(str).str.strip().str.upper() == "DF"]
    for c in df.columns:  # números viram números; texto continua texto
        conv = pd.to_numeric(df[c], errors="coerce")
        if len(df) and conv.notna().sum() == df[c].notna().sum():
            df[c] = conv
    return df.reset_index(drop=True)


def tratar(origem, arquivo):
    """Planilha (caminho/bytes) -> (extracao, (ano, mes), {tabela: DataFrame DF com ANO/MES/ARQUIVO/ABA/TITULO})."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        xls = pd.ExcelFile(io.BytesIO(origem) if isinstance(origem, bytes) else origem)
        ext = data_extracao(xls)
        if ext is None:
            return None, None, {}
        ano, mes = referencia(ext)
        saida = {}
        nomes_abas = {_norm(s): s for s in xls.sheet_names}
        for aba in dict.fromkeys(a for a, _ in TABELAS):
            if aba not in nomes_abas:
                continue
            bruto = pd.read_excel(xls, sheet_name=nomes_abas[aba], header=None)
            blocos = _blocos(bruto)
            for pos, (ini, fim) in enumerate(blocos):
                tab = TABELAS.get((aba, pos))
                if tab is None:
                    continue
                df = _tabela_do_bloco(bruto.iloc[:, ini:fim + 1], aba)
                if df.empty:
                    continue
                titulo = _norm(next((v for v in bruto.iloc[2, ini:fim + 1] if pd.notna(v)), tab))
                df["ANO"], df["MES"], df["ARQUIVO"], df["ABA"], df["TITULO"] = ano, mes, arquivo, aba, titulo
                saida[tab] = df
    return ext, (ano, mes), saida


def _incorporar(atual, novo, ano, mes):
    if atual is not None and len(atual):
        atual = atual[~((atual["ANO"].astype(int) == ano) & (atual["MES"].astype(int) == mes))]
        novo = pd.concat([atual, novo], ignore_index=True)
    return novo.sort_values(["ANO", "MES"], kind="stable").reset_index(drop=True)


def _ja_processados(destino):
    a = ler_parquet(os.path.join(destino, nome_arquivo("LOCALIDADE AREA PF")))
    return set(a["ARQUIVO"].astype(str)) if a is not None and "ARQUIVO" in a else set()


def atualizar(destino, arquivos_locais=(), sess=None, maximo=None):
    """Baixa os relatórios ainda não incorporados (por nome de arquivo) e atualiza as tabelas do app."""
    sess = sess or sessao()
    feitos = _ja_processados(destino)
    fila = [(p, os.path.basename(p), None) for p in arquivos_locais]
    html = sess.get(PAGINA, timeout=60).text
    urls = listar(html)
    if not urls:
        raise ErroColeta("CAF: nenhum .xlsx na página de transparência (mudou?)")
    fila += [(u, u.rsplit("/", 1)[-1], u) for u in urls if u.rsplit("/", 1)[-1] not in feitos]
    novos, ignorados, tabelas = [], [], {}
    for origem, nome, url in fila[:maximo]:
        conteudo = baixar_bytes(url, sess) if url else origem
        ext, ref, tabs = tratar(conteudo, nome)
        if ext is None:
            ignorados.append(nome)
            continue
        if "LOCALIDADE AREA PF" not in tabs:
            raise ErroColeta(f"CAF: {nome} sem a tabela de localidade do DF (layout mudou?)")
        for tab, df in tabs.items():
            if tab not in tabelas:
                tabelas[tab] = ler_parquet(os.path.join(destino, nome_arquivo(tab)))
            tabelas[tab] = _incorporar(tabelas[tab], df, *ref)
        novos.append({"arquivo": nome, "extracao": ext.isoformat(), "referencia": f"{ref[0]}-{ref[1]:02d}"})
    for tab, df in tabelas.items():
        salvar_parquet(df, os.path.join(destino, nome_arquivo(tab)))
    pf = ler_parquet(os.path.join(destino, nome_arquivo("LOCALIDADE AREA PF")))
    ref = None
    if pf is not None and len(pf):
        k = pf["ANO"].astype(int) * 100 + pf["MES"].astype(int)
        ref = f"{int(k.max()) // 100}-{int(k.max()) % 100:02d}"
    gravar_manifesto(destino, "caf", ultima_referencia=ref, novos=novos, layout_antigo_ignorado=ignorados,
                     arquivos_na_fonte=len(urls))
    return {"fonte": "caf", "novos": [n["arquivo"] for n in novos], "ultima_referencia": ref}
