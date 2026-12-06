import unittest
from consolidar_blocos import consolidar

class T(unittest.TestCase):
    def test_year_workers_merge_all_history_without_losing_baseline(self):
        base = {"entes": {"vitoria": {"nome": "Vitória", "anos": {"2019": {"v": 1}}}}}
        partes = [{"entes": {"vitoria": {"nome": "Vitória", "anos": {
            "2019": {"v": 1}, str(ano): {"v": ano}}}}} for ano in range(2020, 2027)]
        result = consolidar(base, partes)["entes"]["vitoria"]["anos"]
        self.assertEqual(result, {"2019": {"v": 1}, **{str(ano): {"v": ano} for ano in range(2020, 2027)}})
        self.assertEqual(base["entes"]["vitoria"]["anos"], {"2019": {"v": 1}})

    def test_same_year_conflicts_fail(self):
        with self.assertRaises(ValueError):
            consolidar({"entes": {}}, [
                {"entes": {"vitoria": {"anos": {"2020": {"v": 1}}}}},
                {"entes": {"vitoria": {"anos": {"2020": {"v": 2}}}}}])

    def test_cada_bloco_contribui_seus_entes(self):
        base = {"entes": {"a": {"v": 1}, "b": {"v": 1}, "c": {"v": 1}}}
        p1 = {"entes": {"a": {"v": 2}, "b": {"v": 1}, "c": {"v": 1}}}
        p2 = {"entes": {"a": {"v": 1}, "b": {"v": 3}, "c": {"v": 1}, "d": {"v": 9}}}
        r = consolidar(base, [p1, p2])["entes"]
        self.assertEqual(r, {"a": {"v": 2}, "b": {"v": 3}, "c": {"v": 1}, "d": {"v": 9}})

    def test_overlapping_changes_fail_instead_of_losing_data(self):
        with self.assertRaises(ValueError):
            consolidar({"entes": {"a": {"v": 1}}}, [
                {"entes": {"a": {"v": 2}}}, {"entes": {"a": {"v": 3}}}])

    def test_closed_history_survives_partial_collection(self):
        history = {"anos": {"2019": {"receita": 20}, "2026": {"receita": 30}}}
        result = consolidar({"entes": {"estado-es": history, "vitoria": {"v": 1}}},
                            [{"entes": {"vitoria": {"v": 2}}}])
        self.assertEqual(result["entes"]["estado-es"], history)

if __name__ == "__main__":
    unittest.main()
