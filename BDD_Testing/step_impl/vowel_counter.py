"""
Self-contained Gauge step implementations (no browser / SUT required).

Faithful to the canonical getgauge Python "vowel count" example.
"""

from getgauge.python import step

VOWELS = "aeiou"


@step("The word <word> has <count> vowels")
def word_has_vowels(word, count):
    actual = sum(1 for ch in word.lower() if ch in VOWELS)
    assert actual == int(count), f"Expected {count} vowels in '{word}', found {actual}"


@step("The vowels in English are <vowels>")
def vowels_are(vowels):
    assert sorted(set(vowels.lower())) == sorted(VOWELS), "Unexpected vowel set"
