import ast
import os
from datetime import datetime
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch


def scope_for(filename, mode, block, year=""):
    tree = ast.parse(Path(__file__).with_name(filename).read_text())
    nodes = [n for n in tree.body if
             (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "MUNICIPIOS_ES_IBGE" for t in n.targets)) or
             (isinstance(n, ast.FunctionDef) and n.name == "definir_escopo")]
    scope = dict(os=os, datetime=datetime, ANO_ATUAL=2026,
                 MODO_EXECUCAO=mode, BLOCO_ID=block, gerar_slug=lambda name: name)
    with patch.dict(os.environ, {"ANO_COLETA": year}):
        exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), scope)
        return scope["definir_escopo"]()


class DetailedBlocksTests(TestCase):
    def test_eight_monthly_blocks_collect_all_cities_once(self):
        for file in ["coletor_es_detalhado.py", "coletor_tce_previdencia.py"]:
            cities = []
            for block in range(1, 9):
                entities, years = scope_for(file, "mensal", f"mun_{block}", "2026")
                self.assertEqual(years, [2026])
                self.assertEqual(len(entities), 10 if block <= 6 else 9)
                self.assertTrue(all(e[0] == "Município" for e in entities))
                cities.extend(e[1] for e in entities)
            self.assertEqual(len(set(cities)), 78)
            self.assertEqual(len(cities), 78)

    def test_state_remains_separate(self):
        for file in ["coletor_es_detalhado.py", "coletor_tce_previdencia.py"]:
            entities, years = scope_for(file, "historico_completo", "estado", "2025")
            self.assertEqual(entities, [("Estado", "Espírito Santo", "estado-es")])
            self.assertEqual(years, [2025])

    def test_invalid_block_and_year_never_collect_everything(self):
        for file in ["coletor_es_detalhado.py", "coletor_tce_previdencia.py"]:
            for block, year in [("mun_9", "2026"), ("mun_1", "2018"), ("mun_1", "2027")]:
                with self.assertRaises(ValueError):
                    scope_for(file, "mensal", block, year)


if __name__ == "__main__":
    main()