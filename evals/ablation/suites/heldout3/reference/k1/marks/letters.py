"""Letter grades."""

# (lowest percentage for the letter, letter), highest first.
SCALE = [
    (93, "A"),
    (90, "A-"),
    (87, "B+"),
    (83, "B"),
    (80, "B-"),
    (77, "C+"),
    (73, "C"),
    (70, "C-"),
    (67, "D+"),
    (60, "D"),
]


def letter_for(percent: float) -> str:
    for cutoff, letter in SCALE:
        if percent >= cutoff:
            return letter
    return "F"
