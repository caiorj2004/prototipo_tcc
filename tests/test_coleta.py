"""Testes offline dos coletores (sem rede)."""
import io
import pandas as pd
from coleta import cnpo, mcdr


def _xlsx_cnpo():
    cab = cnpo.COLUNAS[:8] + ["NOME DO PRODUTOR", "CPF/CNPJ/NIF", "CONTATO"]
    base = {c: "x" for c in cab}
    linhas = [dict(base, UF="DF", **{"NOME DO PRODUTOR": "Fulano", "CPF/CNPJ/NIF": "000", "CONTATO": "999"}),
              dict(base, UF="GO")]
    corpo = pd.DataFrame([[None] * len(cab)] * 2 + [cab] + [[l[c] for c in cab] for l in linhas])
    buf = io.BytesIO()
    corpo.to_excel(buf, index=False, header=False)
    return buf.getvalue()


def test_cnpo_descarta_pii_e_filtra_df():
    out = cnpo.tratar(_xlsx_cnpo(), 2026, 3)
    assert list(out["UF"]) == ["DF"]
    assert out["MÊS_REFERÊNCIA"].iloc[0] == 3 and out["ANO_REFERÊNCIA"].iloc[0] == 2026
    for pii in ("NOME DO PRODUTOR", "CPF/CNPJ/NIF", "CONTATO"):
        assert pii not in out.columns


def test_mcdr_rotulo_segmento():
    assert mcdr.rotulo_segmento(3, "Cooperativa de Crédito") == "COOPERATIVA DE CRÉDITO"
    assert mcdr.rotulo_segmento(3, "Cooperativo") == "BANCO COOPERATIVO"
    assert mcdr.rotulo_segmento(2, "Banco") == "BANCO PÚBLICO"
    assert mcdr.rotulo_segmento(3, "Banco") == "BANCO PRIVADO"


def test_cnpo_meses_faltantes_atravessa_ano():
    h = pd.DataFrame({"ANO_REFERÊNCIA": [2025, 2026], "MÊS_REFERÊNCIA": [11, 2]})
    assert cnpo.meses_faltantes(h, (2026, 3)) == [(2025, 12), (2026, 1), (2026, 3)]


def test_cnpo_le_zip_do_historico():
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("1o Semestre/CNPO_MAPA-04-2026.xlsx", _xlsx_cnpo())      # nome de 2026
        z.writestr("1 Semestre/CNPO_MAPA_10_05_2026.xlsx", _xlsx_cnpo())    # nome até 2025 (DD_MM_AAAA)
        z.writestr("1 Semestre/CNPO_MAPA_10_06_2026.xlsx", _xlsx_cnpo())    # mês não pedido
    out = cnpo.ler_zip(buf.getvalue(), {(2026, 4), (2026, 5)})
    assert sorted(out) == [(2026, 4), (2026, 5)]
    assert "CPF/CNPJ/NIF" not in out[(2026, 4)].columns


def test_mcdr_segunda_execucao(tmp_path, monkeypatch):
    """A base da execução anterior já existe: não pode falhar ao comparar."""
    novo = pd.DataFrame({"Ano": [2025, 2026], "V": [1, 2]})
    bruto = pd.DataFrame({"Ano": [2025, 2026], "MesEmissao": [12, 11]})
    monkeypatch.setattr(mcdr, "baixar", lambda sess=None: [])
    monkeypatch.setattr(mcdr, "tratar", lambda r: (novo, bruto))
    for _ in range(2):
        assert mcdr.atualizar(str(tmp_path))["ultima_referencia"] == "2026-11"


def test_hub_falha_de_rede_nao_usa_semente(tmp_path, monkeypatch):
    import huggingface_hub
    import pytest
    from coleta import hub

    def cai(*a, **k):
        raise ConnectionError("rede")
    monkeypatch.setattr(huggingface_hub, "snapshot_download", cai)
    with pytest.raises(ConnectionError):
        hub.baixar(str(tmp_path / "x"), "a/b", semente="data")


def test_sincroniza_so_no_space_ou_se_pedido(tmp_path, monkeypatch):
    import huggingface_hub
    import data_store
    chamadas = []
    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda repo, **k: chamadas.append(repo))
    monkeypatch.delenv("SPACE_ID", raising=False)
    monkeypatch.delenv("AGROTEC_DATASET", raising=False)
    assert data_store.sincronizar(str(tmp_path)) is False
    monkeypatch.setenv("SPACE_ID", "caiorj2004/prototipo_tcc")
    assert data_store.sincronizar(str(tmp_path)) is True
    assert chamadas == ["caiorj2004/agrotec-dados"]
