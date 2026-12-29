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
