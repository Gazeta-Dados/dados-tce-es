import ast
import asyncio
from contextlib import redirect_stdout
import io
from pathlib import Path
import unittest


SOURCE = Path(__file__).with_name("coletor_tce.py")


def load_selection():
    tree = ast.parse(SOURCE.read_text())
    # Execute only the selection portion, never browser/network or filesystem work.
    selected = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in {"MUNICIPIOS_ES_IBGE", "MUNICIPIOS_ES"}
            for t in node.targets
        ):
            selected.append(node)
        if isinstance(node, ast.FunctionDef) and node.name in {
            "anos_execucao_mensal", "dividir_em_blocos_equilibrados"
        }:
            selected.append(node)
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "main":
            selection = next(n for n in node.body if isinstance(n, ast.If)
                             and isinstance(n.test, ast.Compare)
                             and isinstance(n.test.left, ast.Name)
                             and n.test.left.id == "MODO_EXECUCAO"
                             and isinstance(n.test.comparators[0], ast.Constant)
                             and n.test.comparators[0].value == "teste_rapido")
            selected.append(selection)
    scope = {"ANO_ATUAL": 2026, "MES_ATUAL": 12,
             "gerar_slug": lambda name: name}
    def select(mode, block):
        scope.update(MODO_EXECUCAO=mode, BLOCO_ID=block)
        with redirect_stdout(io.StringIO()):
            exec(compile(ast.Module(body=selected, type_ignores=[]), str(SOURCE), "exec"), scope)
        return scope["anos_alvo"], scope["entes_alvo"]
    return scope, select


class SelectionTests(unittest.TestCase):
    def test_monthly_eight_blocks_cover_78_cities_once(self):
        _, select = load_selection()
        cities, states = [], []
        for block in range(1, 9):
            years, entities = select("mensal", str(block))
            self.assertEqual(years, [2026])
            group = [e["nome"] for e in entities if e["tipo"] == "Município"]
            self.assertEqual(len(group), 10 if block <= 6 else 9)
            cities.extend(group)
            states.extend(e for e in entities if e["tipo"] == "Estado")
        self.assertEqual(len(cities), 78)
        self.assertEqual(len(set(cities)), 78)
        self.assertEqual(len(states), 1)

    def test_historical_mode_and_state_block(self):
        _, select = load_selection()
        years, entities = select("historico_completo", "estado")
        self.assertEqual(years, list(range(2019, 2027)))
        self.assertEqual([e["nome"] for e in entities], ["Espírito Santo"])

    def test_all_block_preserves_all_entities(self):
        _, select = load_selection()
        _, entities = select("mensal", "todos")
        self.assertEqual(len(entities), 79)

    def test_quick_mode_not_overwritten_by_block(self):
        _, select = load_selection()
        years, entities = select("teste_rapido", "8")
        self.assertEqual(years, [2025, 2026])
        self.assertEqual([e["nome"] for e in entities], ["Espírito Santo", "Afonso Cláudio"])

    def test_january_includes_previous_december(self):
        scope, select = load_selection()
        scope["MES_ATUAL"] = 1
        years, _ = select("mensal", "2")
        self.assertEqual(years, [2025, 2026])

    def test_invalid_configuration_fails_explicitly(self):
        _, select = load_selection()
        with self.assertRaises(ValueError):
            select("mensal", "9")
        with self.assertRaises(ValueError):
            select("inexistente", "todos")


if __name__ == "__main__":
    unittest.main()