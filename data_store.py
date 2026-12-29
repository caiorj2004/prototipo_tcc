"""Sincroniza `data/` com o dataset do Hugging Face antes de o app carregar as páginas.

O fluxo semanal (`.github/workflows/atualizar-dados.yml`) publica os Parquet atualizados no dataset
`AGROTEC_DATASET`. Ao iniciar no Space, o app baixa o que mudou (verificação por hash, rápido). Se o dataset não
existir, a rede falhar ou `AGROTEC_DATASET=off`, o app segue com os arquivos empacotados em `data/`.
"""
import os

PADRAO = "caiorj2004/agrotec-dados"


def sincronizar(destino=None, repo=None):
    # Fora do Space (máquina local, testes) só sincroniza se AGROTEC_DATASET for definido: baixar aqui
    # sobrescreveria os arquivos versionados de data/ no clone do Git.
    repo = repo or os.environ.get("AGROTEC_DATASET") or (PADRAO if os.environ.get("SPACE_ID") else "off")
    if repo.lower() in ("", "off", "0", "false"):
        return False
    destino = destino or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    try:
        from huggingface_hub import snapshot_download
        snapshot_download(repo, repo_type="dataset", local_dir=destino,
                          allow_patterns=["*.parquet", "_manifesto.json"], token=(os.environ.get("HF_TOKEN") or None),
                          etag_timeout=15)
        print(f"[data_store] dados sincronizados de {repo}")
        return True
    except Exception as e:
        print(f"[data_store] usando os dados empacotados ({type(e).__name__}: {str(e)[:120]})")
        return False
