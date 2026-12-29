"""Estado e publicação dos dados no Hugging Face Hub (repositório do tipo dataset).

O dataset guarda só os Parquet e o manifesto (`_manifesto.json`). O fluxo semanal baixa o estado atual,
roda os coletores em cima dele (atualização incremental) e publica o que mudou. Se algo mudou, reinicia o
Space para ele recarregar os dados (sem rebuild da imagem). Token: variável de ambiente HF_TOKEN.
"""
import glob
import os
import shutil

PADROES = ["*.parquet", "_manifesto.json"]


def _api():
    from huggingface_hub import HfApi
    return HfApi(token=(os.environ.get("HF_TOKEN") or None))


def baixar(destino, repo, semente=None):
    """Baixa o estado atual do dataset para `destino`. Se o dataset ainda não existir/estiver vazio,
    parte dos Parquet que já estão no repositório de código (`semente`, normalmente `data/`)."""
    os.makedirs(destino, exist_ok=True)
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import RepositoryNotFoundError
    try:
        snapshot_download(repo, repo_type="dataset", local_dir=destino, allow_patterns=PADROES,
                          token=(os.environ.get("HF_TOKEN") or None))
    except RepositoryNotFoundError:
        # só o dataset inexistente leva à semente. Falha de rede tem de interromper: seguir com a semente
        # publicaria por cima do dataset uma base mais antiga.
        print("[hub] dataset ainda não existe; usando a semente")
    if semente and not glob.glob(os.path.join(destino, "*.parquet")):
        for p in glob.glob(os.path.join(semente, "*.parquet")):
            shutil.copy2(p, destino)
        print(f"[hub] semente copiada de {semente}")
    return destino


def _parquets(api, repo):
    """{arquivo: hash} dos Parquet publicados."""
    info = api.repo_info(repo, repo_type="dataset", files_metadata=True)
    return {s.rfilename: (s.lfs.sha256 if s.lfs else s.blob_id)
            for s in info.siblings if s.rfilename.endswith(".parquet")}


def publicar(pasta, repo, space=None, mensagem="Atualização automática dos dados", criar=False, simular=False):
    """Envia `pasta` ao dataset e reinicia o Space só se algum Parquet mudou (o manifesto muda a cada execução)."""
    if simular:
        print(f"[hub] simulação: enviaria {sorted(os.listdir(pasta))} para {repo}")
        return False
    if not os.environ.get("HF_TOKEN"):
        raise SystemExit("[hub] HF_TOKEN ausente: cadastre o secret em Settings > Secrets and variables > Actions")
    api = _api()
    if criar:
        api.create_repo(repo, repo_type="dataset", exist_ok=True)
    antes = _parquets(api, repo)
    api.upload_folder(folder_path=pasta, repo_id=repo, repo_type="dataset",
                      allow_patterns=PADROES, commit_message=mensagem)
    depois = _parquets(api, repo)
    mudou = antes != depois
    alterados = sorted(k for k in depois if depois[k] != antes.get(k))
    print(f"[hub] {repo}: {len(alterados)} arquivo(s) de dados alterado(s) {alterados}")
    if mudou and space:
        api.restart_space(space)
        print(f"[hub] Space {space} reiniciado")
    return mudou


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("baixar"); b.add_argument("destino"); b.add_argument("--repo", required=True); b.add_argument("--semente")
    p = sub.add_parser("publicar"); p.add_argument("pasta"); p.add_argument("--repo", required=True)
    p.add_argument("--space"); p.add_argument("--criar", action="store_true"); p.add_argument("--simular", action="store_true")
    a = ap.parse_args()
    if a.cmd == "baixar":
        baixar(a.destino, a.repo, a.semente)
    else:
        publicar(a.pasta, a.repo, a.space, criar=a.criar, simular=a.simular)
