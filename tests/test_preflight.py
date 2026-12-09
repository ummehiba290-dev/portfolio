import unittest

import preflight


class TestProductionPreflight(unittest.TestCase):
    def test_preflight_entrypoint_is_available(self):
        self.assertTrue(callable(preflight.main))


if __name__ == "__main__":
    unittest.main()
