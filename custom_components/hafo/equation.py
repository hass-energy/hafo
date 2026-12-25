"""Read an equation of entities, such as ``sensor.load - (sensor.ac + sensor.car)``.

An entity on its own is the simplest equation there is. What a weather entity
forecasts is written like ``weather.home.temperature``.
"""

from dataclasses import dataclass
from enum import StrEnum
import re
from typing import NoReturn

from homeassistant.core import HomeAssistant

ENTITY = re.compile(r"weather\.[a-z0-9_]+\.[a-z_]+|[a-z][a-z0-9_]*\.[a-z0-9_]+")
_TOKEN = re.compile(
    rf"\s*(?:(?P<entity>{ENTITY.pattern})|(?P<number>\d+(?:\.\d*)?|\.\d+)|(?P<symbol>[-+*/()]|[^-+*/()\s]+))"
)
# Parentheses and signs inside one another, which each take some of Python's stack
MAX_DEPTH = 50


class Operator(StrEnum):
    """What to do with the last values."""

    ADD = "+"
    SUBTRACT = "-"
    MULTIPLY = "*"
    DIVIDE = "/"
    NEGATE = "negate"


class Fault(StrEnum):
    """What is wrong with an equation."""

    UNEXPECTED = "equation_unexpected"
    UNFINISHED = "equation_unfinished"
    TOO_DEEP = "equation_too_deep"
    NO_ENTITY = "equation_no_entity"


class EquationSyntaxError(ValueError):
    """An equation can't be read."""

    def __init__(self, fault: Fault, text: str = "") -> None:
        """Initialize with what is wrong, and the text that is."""
        super().__init__(fault, text)
        self.fault = fault
        self.text = text


@dataclass(frozen=True)
class Entity:
    """An entity's value."""

    entity_id: str


type Step = float | Entity | Operator


def parse(text: str) -> tuple[Step, ...]:
    """Return an equation in the order to work it out: values, each operator after the ones it applies to."""
    steps = _Parser(text).parse()
    if not any(isinstance(step, Entity) for step in steps):
        raise EquationSyntaxError(Fault.NO_ENTITY)
    return steps


def entities_in(text: str) -> tuple[str, ...]:
    """Return the entities an equation uses, in the order they first appear."""
    return tuple(dict.fromkeys(step.entity_id for step in parse(text) if isinstance(step, Entity)))


def with_names(hass: HomeAssistant, equation: str) -> str:
    """Return an equation with its entities' names in place of their IDs."""
    return ENTITY.sub(lambda match: state.name if (state := hass.states.get(match[0])) else match[0], equation)


class _Parser:
    """Reads sums of products of values, where a value can be a sum in parentheses."""

    def __init__(self, text: str) -> None:
        self._tokens = [(match.lastgroup, match[match.lastgroup or 0]) for match in _TOKEN.finditer(text)]
        self._position = 0
        self._depth = 0
        self._steps: list[Step] = []

    def parse(self) -> tuple[Step, ...]:
        self._sum()
        if self._position < len(self._tokens):
            self._fail()
        return tuple(self._steps)

    def _sum(self) -> None:
        self._product()
        while operator := self._take("+", "-"):
            self._product()
            self._steps.append(Operator(operator))

    def _product(self) -> None:
        self._value()
        while operator := self._take("*", "/"):
            self._value()
            self._steps.append(Operator(operator))

    def _value(self) -> None:
        self._depth += 1
        if self._depth > MAX_DEPTH:
            raise EquationSyntaxError(Fault.TOO_DEEP)
        if self._take("-"):
            self._value()
            self._steps.append(Operator.NEGATE)
        elif self._take("("):
            self._sum()
            if not self._take(")"):
                self._fail()
        else:
            kind, token = self._tokens[self._position] if self._position < len(self._tokens) else (None, "")
            if kind not in ("entity", "number"):
                self._fail()
            self._steps.append(Entity(token) if kind == "entity" else float(token))
            self._position += 1
        self._depth -= 1

    def _take(self, *symbols: str) -> str | None:
        """Return the next token and move past it, if it is one of some symbols."""
        if self._position == len(self._tokens) or self._tokens[self._position][1] not in symbols:
            return None
        self._position += 1
        return self._tokens[self._position - 1][1]

    def _fail(self) -> NoReturn:
        """Report the next token as out of place."""
        if self._position == len(self._tokens):
            raise EquationSyntaxError(Fault.UNFINISHED)
        raise EquationSyntaxError(Fault.UNEXPECTED, self._tokens[self._position][1])
