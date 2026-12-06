"""Planeja um ano por worker; histórico vazio abrange 2019 até o ano atual."""
import json
import os
from datetime import datetime, timezone


def anos_da_coleta(modo, ano="", agora=None):
    agora = agora or datetime.now(timezone.utc)
    if modo not in {"mensal", "historico_completo", "teste_rapido"}:
        raise ValueError(f"Modo inválido: {modo}")
    if modo == "historico_completo":
        if not ano.strip():
            return list(range(2019, agora.year + 1))
        if not ano.isdigit() or not 2019 <= int(ano) <= agora.year:
            raise ValueError("Ano deve estar entre 2019 e o ano atual")
        return [int(ano)]
    if modo == "teste_rapido":
        return [agora.year]
    return [agora.year - 1, agora.year] if agora.month == 1 else [agora.year]


if __name__ == "__main__":
    anos = anos_da_coleta(os.getenv("MODO", "mensal"), os.getenv("ANO", ""))
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"anos={json.dumps(anos)}\n")
    print(f"Anos programados: {anos}")