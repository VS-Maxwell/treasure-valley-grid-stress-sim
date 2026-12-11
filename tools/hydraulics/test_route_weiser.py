import json
import unittest

from route_weiser import DAY, SOURCE, read_inflows, step


class Routing(unittest.TestCase):
    def test_constant_flow(self):
        self.assertEqual(step(5, 5, DAY, 6 * 3600), (5, 5 * DAY, 0))

    def test_decay(self):
        q, volume, residual = step(0, 10, 3600, 3600)
        self.assertAlmostEqual(q, 3.678794411714423)
        self.assertAlmostEqual(volume, 36000 * (1 - q / 10))
        self.assertAlmostEqual(residual, 0)

    def test_real_input_conservation_and_bounded_response(self):
        rows = read_inflows(SOURCE.read_bytes())
        q = rows[0][1] * 0.3048 ** 3
        for _, cfs in rows:
            inflow = cfs * 0.3048 ** 3
            end, volume, residual = step(inflow, q, DAY, 64800)
            self.assertLessEqual(min(q, inflow), end)
            self.assertLessEqual(end, max(q, inflow))
            self.assertGreater(volume, 0)
            self.assertLess(abs(residual), 1e-5)
            q = end

    def test_missing_or_unapproved_input(self):
        data = json.loads(SOURCE.read_bytes())
        data["features"][0]["properties"]["approval_status"] = "Provisional"
        with self.assertRaises(ValueError):
            read_inflows(json.dumps(data))
        data["features"].pop(0)
        with self.assertRaises(ValueError):
            read_inflows(json.dumps(data))
