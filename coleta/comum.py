"""Utilitários comuns: sessão HTTP com retentativas, gravação atômica de Parquet e manifesto."""
import json
import os
import tempfile
import datetime as dt

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

UA = "agrotec-coleta/1.0 (+https://github.com/caiorj2004/prototipo_tcc)"
MANIFESTO = "_manifesto.json"


class ErroColeta(RuntimeError):
    """Falha esperada de uma fonte (layout mudou, resposta vazia, validação reprovada)."""


def sessao():
    s = requests.Session()
    retry = Retry(total=4, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"] = UA
    return s


def baixar_bytes(url, sess=None, timeout=180):
    sess = sess or sessao()
    r = sess.get(url, timeout=timeout)
    r.raise_for_status()
    return r.content


def salvar_parquet(df, caminho):
    """Grava em arquivo temporário e troca no final: uma queda no meio não deixa Parquet corrompido."""
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".parquet", dir=os.path.dirname(os.path.abspath(caminho)))
    os.close(fd)
    try:
        df.to_parquet(tmp, index=False)
        os.replace(tmp, caminho)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def ler_parquet(caminho):
    return pd.read_parquet(caminho) if os.path.exists(caminho) else None


def ler_manifesto(destino):
    p = os.path.join(destino, MANIFESTO)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def gravar_manifesto(destino, fonte, **info):
    m = ler_manifesto(destino)
    m[fonte] = {**m.get(fonte, {}), **info,
                "verificado_em": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    with open(os.path.join(destino, MANIFESTO), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2, sort_keys=True)
    return m
