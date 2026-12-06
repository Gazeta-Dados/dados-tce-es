"""Junta arquivos brutos dos coletores principal, mensal/funções e previdência.

Uso: python consolidar_blocos.py <arquivo_base.json> <pasta_com_partes>
Cada parte é o mesmo arquivo bruto salvo por um bloco. Para cada ente, fica a
versão que o bloco alterou em relação à base; entes não coletados ficam como estavam.
"""
import glob, json, os, sys
from datetime import datetime


def consolidar(base, partes):
    entes = dict(base.get("entes", {}))
    alterados = {}
    for parte in partes:
        for slug, dados in parte.get("entes", {}).items():
            if dados != base.get("entes", {}).get(slug):
                if slug in alterados and alterados[slug] != dados:
                    raise ValueError(f"Dois blocos alteraram o mesmo ente: {slug}")
                alterados[slug] = dados
                entes[slug] = dados
    return {**base, "entes": entes, "ultima_atualizacao": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}


def main():
    destino, pasta = sys.argv[1], sys.argv[2]
    nome = os.path.basename(destino)
    base = json.load(open(destino, encoding="utf-8")) if os.path.exists(destino) else {"entes": {}}
    arquivos = sorted(glob.glob(os.path.join(pasta, "**", nome), recursive=True))
    if not arquivos:
        sys.exit(f"Nenhuma parte encontrada para {nome}")
    partes = [json.load(open(a, encoding="utf-8")) for a in arquivos]
    final = consolidar(base, partes)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(final, f, ensure_ascii=False)
    if nome == "tce_es_consolidado.json":
        pasta_entes = os.path.join(os.path.dirname(destino), "municipios")
        os.makedirs(pasta_entes, exist_ok=True)
        for slug, dados in final["entes"].items():
            if not slug or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in slug):
                raise ValueError(f"Slug inválido: {slug}")
            with open(os.path.join(pasta_entes, f"{slug}.json"), "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False)
    print(f"[CONSOLIDAÇÃO] {nome}: {len(arquivos)} blocos, {len(final['entes'])} entes.")


if __name__ == "__main__":
    main()
