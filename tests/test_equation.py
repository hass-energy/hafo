"""Tests for reading equations."""

import pytest

from custom_components.hafo.equation import EquationSyntaxError, Fault, entities_in, parse

VALUES = {"sensor.a": 12.0, "sensor.b_2": 5.0, "number.3d": 2.0}


def _result(equation: str) -> float:
    """Work an equation out with Python's own arithmetic on the steps."""
    stack: list[float] = []
    for step in parse(equation):
        if isinstance(step, float | int):
            stack.append(step)
        elif step == "negate":
            stack.append(-stack.pop())
        elif isinstance(step, str):
            right, left = stack.pop(), stack.pop()
            stack.append({"+": left + right, "-": left - right, "*": left * right, "/": left / right}[step])
        else:
            stack.append(VALUES[step.entity_id])
    (result,) = stack
    return result


@pytest.mark.parametrize(
    ("equation", "expected"),
    [
        ("sensor.a", 12),
        (" sensor.a-sensor.b_2 ", 7),
        ("sensor.a - sensor.b_2 - number.3d", 5),
        ("sensor.a - (sensor.b_2 - number.3d)", 9),
        ("sensor.a + sensor.b_2 * number.3d", 22),
        ("(sensor.a + sensor.b_2) * number.3d", 34),
        ("sensor.a / number.3d / 3", 2),
        ("-sensor.a * -.5", 6),
        ("sensor.a - -(1.5 + 2)", 15.5),
    ],
)
def test_the_usual_order_applies(equation: str, expected: float) -> None:
    """Multiplication goes before addition, equals go left to right, and parentheses go first."""
    assert _result(equation) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("equation", "fault", "text"),
    [
        ("", Fault.UNFINISHED, ""),
        ("sensor.a -", Fault.UNFINISHED, ""),
        ("(sensor.a", Fault.UNFINISHED, ""),
        ("sensor.a sensor.b", Fault.UNEXPECTED, "sensor.b"),
        ("sensor.a)", Fault.UNEXPECTED, ")"),
        ("sensor.a + * 2", Fault.UNEXPECTED, "*"),
        ("House load", Fault.UNEXPECTED, "House"),
        ("sensor.a ^ 2", Fault.UNEXPECTED, "^"),
        ("sensor.a * 1.2.3", Fault.UNEXPECTED, ".3"),
        ("sensor.a.b", Fault.UNEXPECTED, ".b"),
        ("1 + 2", Fault.NO_ENTITY, ""),
        ("(" * 5000 + "sensor.a", Fault.TOO_DEEP, ""),
        ("-" * 5000 + "sensor.a", Fault.TOO_DEEP, ""),
    ],
)
def test_mistakes_are_pointed_out(equation: str, fault: Fault, text: str) -> None:
    """The first thing that is wrong is reported."""
    with pytest.raises(EquationSyntaxError) as raised:
        parse(equation)
    assert (raised.value.fault, raised.value.text) == (fault, text)


def test_a_long_equation_is_fine() -> None:
    """Only what is inside one another is limited."""
    assert _result(" + ".join(["sensor.a"] * 3000)) == 36000


def test_the_entities_of_an_equation() -> None:
    """Each is listed once."""
    assert entities_in("(sensor.b + sensor.a) / sensor.b") == ("sensor.b", "sensor.a")


def test_what_a_weather_entity_forecasts() -> None:
    """The value is a part of the name."""
    assert entities_in("weather.home.dew_point - sensor.a*2") == ("weather.home.dew_point", "sensor.a")
