"""Coleta automática das fontes recorrentes do app (CNPO, CAF, Crédito Rural, IBGE PAM/PPM).

Cada módulo baixa a fonte oficial, trata, valida e atualiza o Parquet correspondente
com o mesmo formato que o app já lê. Uso: `python -m coleta.atualizar --help`.
"""
