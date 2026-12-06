import unittest
from datetime import datetime, timezone
from planejar_coleta import anos_da_coleta


class HistoryPlanTests(unittest.TestCase):
    def test_full_history_includes_every_year_until_current(self):
        self.assertEqual(anos_da_coleta("historico_completo", agora=datetime(2026, 12, 6, tzinfo=timezone.utc)),
                         [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026])

    def test_optional_single_year_for_retry(self):
        self.assertEqual(anos_da_coleta("historico_completo", "2020", datetime(2026, 12, 6)), [2020])

    def test_monthly_does_not_recollect_full_history(self):
        self.assertEqual(anos_da_coleta("mensal", agora=datetime(2026, 12, 6)), [2026])
        self.assertEqual(anos_da_coleta("mensal", agora=datetime(2027, 1, 6)), [2026, 2027])

    def test_invalid_history_year_rejected(self):
        for year in ["2018", "2027", "2020-2026", "abc"]:
            with self.assertRaises(ValueError):
                anos_da_coleta("historico_completo", year, datetime(2026, 12, 6))