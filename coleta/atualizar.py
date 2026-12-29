"""Roda os coletores. Exemplos:

    python -m coleta.atualizar --destino staging                     # todas as fontes
    python -m coleta.atualizar --destino staging --fonte mcdr ibge   # só algumas
    python -m coleta.atualizar --destino staging --cnpo-arquivos "Parcial 2026/CNPO_MAPA 21-01-2026.xlsx"

Cada fonte roda isolada: se uma falha, as outras seguem e o código de saída é 1 no final.
"""
import argparse
import json
import sys
import traceback

from . import caf, cnpo, ibge, mcdr

FONTES = ("cnpo", "caf", "mcdr", "ibge")


def executar(destino, fontes=FONTES, cnpo_arquivos=(), caf_arquivos=()):
    resultados, falhas = [], []
    for f in fontes:
        try:
            if f == "cnpo":
                r = cnpo.atualizar(destino, cnpo_arquivos)
            elif f == "caf":
                r = caf.atualizar(destino, caf_arquivos)
            elif f == "mcdr":
                r = mcdr.atualizar(destino)
            elif f == "ibge":
                r = ibge.atualizar(destino)
            else:
                raise ValueError(f"fonte desconhecida: {f}")
            resultados.append(r)
            print(f"[ok] {f}: {json.dumps(r, ensure_ascii=False)}")
        except Exception as e:
            falhas.append(f)
            print(f"[FALHOU] {f}: {type(e).__name__}: {e}", file=sys.stderr)
            traceback.print_exc()
    return resultados, falhas


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--destino", required=True, help="pasta com os Parquet (estado atual) que será atualizada")
    ap.add_argument("--fonte", nargs="+", choices=FONTES, default=list(FONTES))
    ap.add_argument("--cnpo-arquivos", nargs="*", default=[], help="CNPO_MAPA DD-MM-AAAA.xlsx locais para incorporar")
    ap.add_argument("--caf-arquivos", nargs="*", default=[], help="relatórios mensais do CAF (.xlsx) locais")
    a = ap.parse_args(argv)
    _, falhas = executar(a.destino, a.fonte, a.cnpo_arquivos, a.caf_arquivos)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
