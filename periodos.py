"""Rótulos de período dos rodapés, calculados dos dados (a base é atualizada sem mexer no código)."""
import json
import os

import pandas as pd


def periodo_mensal(dfs, col_ano, col_mes, prefixo="Posição mensal"):
    """Ex.: 'Posição mensal (01/2017 a 12/2026)'."""
    chaves = []
    for df in dfs:
        if df is not None and not df.empty and {col_ano, col_mes} <= set(df.columns):
            k = pd.to_numeric(df[col_ano], errors="coerce") * 100 + pd.to_numeric(df[col_mes], errors="coerce")
            chaves += k.dropna().astype(int).unique().tolist()
    if not chaves:
        return prefixo
    a, b = min(chaves), max(chaves)
    return f"{prefixo} ({a % 100:02d}/{a // 100} a {b % 100:02d}/{b // 100})"


def periodo_anual(df, col_ano, fonte=None, data_dir="data/"):
    """Ex.: '2017–2026 (2026 até 11/2026)'; o mês vem do manifesto da coleta, quando o último ano é parcial."""
    if df is None or df.empty or col_ano not in df.columns:
        return ""
    anos = pd.to_numeric(df[col_ano], errors="coerce").dropna().astype(int)
    texto = f"{anos.min()}–{anos.max()}"
    try:
        with open(os.path.join(data_dir, "_manifesto.json"), encoding="utf-8") as f:
            ref = json.load(f)[fonte]["ultima_referencia"]
        ano, mes = map(int, ref.split("-"))
        if ano == anos.max() and mes < 12:
            texto += f" ({ano} até {mes:02d}/{ano})"
    except Exception:
        pass
    return texto
