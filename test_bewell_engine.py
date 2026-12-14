import unittest
from datetime import datetime, timezone

import notification_scheduler as ns
import scientific_engine as se


class BeWellEngineTests(unittest.TestCase):
    def test_especial_hides_price_and_inherits_elite(self):
        spec = se.PLAN_RULES["especial"]
        self.assertIsNone(spec["price_cop"])
        self.assertFalse(spec["display_price"])
        self.assertEqual(spec["effective_tier"], "elite")

    def test_anthropometry_and_neat(self):
        anthro = se.compute_anthropometry(74, 178)
        self.assertEqual(anthro["bmi"], 23.4)
        self.assertLess(anthro["healthy_weight_min_kg"], anthro["healthy_weight_max_kg"])
        neat = se.estimate_neat_kcal([{"hours_per_day": 6, "intensity": "sedentaria"}])
        self.assertEqual(neat, 120.0)

    def test_clinical_flags(self):
        res = se.evaluate_clinical_flags(
            parq_answers=[False, True],
            dass21={"depression": [3] * 7, "anxiety": [0] * 7, "stress": [0] * 7},
        )
        self.assertTrue(res["parq_positive"])
        self.assertTrue(res["dass21_severe_or_higher"])
        self.assertTrue(res["requires_professional_clearance"])

    def test_coach_b_exact_cues_and_calories(self):
        self.assertEqual(se.COACH_B_CUES["start_exercise"], "inicia")
        self.assertEqual(se.COACH_B_CUES["start_rest"], "descansa")
        self.assertEqual(se.COACH_B_CUES["next_set"], "prepárate para la siguiente serie")
        self.assertEqual(se.COACH_B_CUES["next_exercise"], "ahora vamos al siguiente ejercicio")
        self.assertEqual(se.COACH_B_CUES["finish_workout"], "hemos terminado el entreno")
        self.assertEqual(se.estimate_live_calories(70, 1800, met=6.0), 210.0)

    def test_daily_notifications_and_quiet_hours(self):
        # 15:00 UTC = 10:00 America/Bogota (fuera de silencio)
        day_utc = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)
        notifs = ns.build_daily_notifications("especial", now_utc=day_utc, daily_tasks=["Entreno"])
        self.assertEqual(len(notifs), 5)
        self.assertTrue(any(n["type"] == "active_break" and n["options"] for n in notifs))
        self.assertIsNotNone(ns.build_weekly_elite_checkin_prompt("especial"))

        # 04:00 UTC = 23:00 del día anterior en America/Bogota (dentro de silencio)
        night_utc = datetime(2026, 12, 14, 4, 0, tzinfo=timezone.utc)
        self.assertEqual(ns.build_daily_notifications("elite", now_utc=night_utc), [])


if __name__ == "__main__":
    unittest.main()
