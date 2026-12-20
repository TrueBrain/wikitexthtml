from typing import Optional


def parse_number(value: str) -> Optional[int]:
    # Not isnumeric(), as that also accepts characters like "²".
    if not value.isdecimal():
        return None

    try:
        return int(value)
    except ValueError:
        # Python limits how many digits it is willing to convert.
        return None
