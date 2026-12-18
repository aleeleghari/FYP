"""
Self-contained Gauge step implementations (no browser / SUT required).

Faithful to the canonical getgauge Python "calculator" example. Used as
mapping-corpus variety: `multiply` is intentionally left without a matching
spec step so the mapping engine has an unmapped-implementation case to report.
"""

from getgauge.python import step


@step("Add <a> and <b> to get <result>")
def add(a, b, result):
    assert int(a) + int(b) == int(result), f"{a} + {b} != {result}"


@step("Subtract <b> from <a> to get <result>")
def subtract(b, a, result):
    # Gauge binds parameters positionally, in the order they appear in the step
    # text -- here <b> comes before <a> -- so the signature must be (b, a, result)
    # and not (a, b, result), or the two values arrive swapped.
    assert int(a) - int(b) == int(result), f"{a} - {b} != {result}"


@step("Multiply <a> and <b> to get <result>")
def multiply(a, b, result):
    assert int(a) * int(b) == int(result), f"{a} * {b} != {result}"
