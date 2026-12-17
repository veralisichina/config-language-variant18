import unittest

from src.config_parser import ConfigError, parse_config


class ParseConfigTests(unittest.TestCase):
    def test_integer(self):
        self.assertEqual(parse_config("42"), 42)

    def test_empty_and_nested_arrays(self):
        self.assertEqual(parse_config("({1, ({2, 3}), 4})"), [1, [2, 3], 4])
        self.assertEqual(parse_config("({})"), [])

    def test_multiline_comment(self):
        self.assertEqual(parse_config("{# comment\nmore #} 7"), 7)

    def test_definition_and_expression(self):
        source = "(def base 12) ^(base + 3)"
        self.assertEqual(parse_config(source), 15)

    def test_subtraction_and_modulo(self):
        self.assertEqual(parse_config("^(20 - 5 mod 3)"), 18)

    def test_constants_inside_arrays(self):
        source = "(def n 5) ({n, ^(n + 2), ({n})})"
        self.assertEqual(parse_config(source), [5, 7, [5]])

    def test_multiple_top_level_values(self):
        self.assertEqual(parse_config("1 2"), [1, 2])

    def test_unknown_constant(self):
        with self.assertRaisesRegex(ConfigError, "Неизвестная константа"):
            parse_config("^(missing + 1)")

    def test_modulo_by_zero(self):
        with self.assertRaisesRegex(ConfigError, "на ноль"):
            parse_config("^(10 mod 0)")

    def test_bad_syntax(self):
        with self.assertRaisesRegex(ConfigError, "Синтаксическая ошибка"):
            parse_config("({1, 2]")

    def test_duplicate_definition(self):
        with self.assertRaisesRegex(ConfigError, "уже объявлена"):
            parse_config("(def x 1) (def x 2) 3")


if __name__ == "__main__":
    unittest.main()
