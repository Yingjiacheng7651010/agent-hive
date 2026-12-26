"""Acceptance tests for the local temperature converter."""
import unittest

from temperature import celsius_to_fahrenheit


class TestCelsiusToFahrenheit(unittest.TestCase):
    def test_freezing_point(self):
        self.assertEqual(celsius_to_fahrenheit(0), 32)

    def test_boiling_point(self):
        self.assertEqual(celsius_to_fahrenheit(100), 212)

    def test_negative_crossover(self):
        self.assertEqual(celsius_to_fahrenheit(-40), -40)

    def test_fractional_input(self):
        self.assertEqual(celsius_to_fahrenheit(12.5), 54.5)

    def test_result_is_numeric(self):
        self.assertIsInstance(celsius_to_fahrenheit(20), (int, float))


if __name__ == "__main__":
    unittest.main()
