"""Parser and evaluator for the educational configuration language, variant 18."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from typing import Any

from lark import Lark, Transformer, UnexpectedInput, v_args


GRAMMAR = r"""
    start: item*
    ?item: definition | value
    definition: "(def" NAME value ")"
    ?value: NUMBER                         -> number
          | array
          | constant_expression
    array: "(" "{" [array_value ("," array_value)* [","]] "}" ")"
    ?array_value: value | NAME                 -> name
    constant_expression: "^" "(" expression ")"
    ?expression: expression "+" term     -> add
               | expression "-" term      -> subtract
               | term
    ?term: term "mod" factor              -> modulo
         | factor
    ?factor: NUMBER                        -> number
           | NAME                          -> name
           | "(" expression ")"           -> grouped
    NAME: /[a-zA-Z]+/
    NUMBER: /\d+/
    COMMENT: /\{#[\s\S]*?#\}/
    %ignore COMMENT
    %import common.WS
    %ignore WS
"""


class ConfigError(ValueError):
    """Raised when input is invalid or a constant cannot be evaluated."""


@dataclass(frozen=True)
class Definition:
    name: str
    value: Any


@dataclass(frozen=True)
class NameReference:
    name: str


@dataclass(frozen=True)
class BinaryExpression:
    operator: str
    left: Any
    right: Any


@dataclass(frozen=True)
class ModExpression:
    left: Any
    right: Any


@v_args(inline=True)
class BuildTree(Transformer):
    def start(self, *items: Any) -> list[Any]:
        return list(items)

    def number(self, token: Any) -> int:
        return int(token)

    def name(self, token: Any) -> NameReference:
        return NameReference(str(token))

    def array(self, *values: Any) -> list[Any]:
        return [value for value in values if value is not None]

    def definition(self, name: Any, value: Any) -> Definition:
        return Definition(str(name), value)

    def constant_expression(self, expression: Any) -> Any:
        return expression

    def add(self, left: Any, right: Any) -> BinaryExpression:
        return BinaryExpression("+", left, right)

    def subtract(self, left: Any, right: Any) -> BinaryExpression:
        return BinaryExpression("-", left, right)

    def modulo(self, left: Any, right: Any) -> ModExpression:
        return ModExpression(left, right)

    def grouped(self, expression: Any) -> Any:
        return expression


_PARSER = Lark(GRAMMAR, parser="lalr", start="start")


def _evaluate(node: Any, constants: dict[str, Any]) -> Any:
    if isinstance(node, NameReference):
        if node.name not in constants:
            raise ConfigError(f"Неизвестная константа: {node.name}")
        return constants[node.name]
    if isinstance(node, BinaryExpression):
        left, right = _evaluate(node.left, constants), _evaluate(node.right, constants)
        return left + right if node.operator == "+" else left - right
    if isinstance(node, ModExpression):
        left, right = _evaluate(node.left, constants), _evaluate(node.right, constants)
        if right == 0:
            raise ConfigError("Деление по модулю на ноль")
        return left % right
    if isinstance(node, list):
        return [_evaluate(value, constants) for value in node]
    return node


def parse_config(source: str) -> Any:
    """Parse source and return its JSON-compatible value(s).

    Definitions are evaluated in declaration order. A single top-level value
    is returned directly. Multiple values are returned as a JSON array.
    Definitions themselves do not appear in the output.
    """
    try:
        tree = _PARSER.parse(source)
        items = BuildTree().transform(tree)
        constants: dict[str, Any] = {}
        values: list[Any] = []
        for item in items:
            if isinstance(item, Definition):
                if item.name in constants:
                    raise ConfigError(f"Константа уже объявлена: {item.name}")
                constants[item.name] = _evaluate(item.value, constants)
            else:
                values.append(_evaluate(item, constants))
        if not values:
            raise ConfigError("Вход не содержит значений для вывода")
        return values[0] if len(values) == 1 else values
    except UnexpectedInput as exc:
        context = exc.get_context(source, span=35).strip()
        raise ConfigError(f"Синтаксическая ошибка около строки {exc.line}, столбца {exc.column}:\n{context}") from exc
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError(f"Ошибка разбора: {exc}") from exc


def main() -> int:
    source = sys.stdin.read()
    try:
        result = parse_config(source)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except ConfigError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
