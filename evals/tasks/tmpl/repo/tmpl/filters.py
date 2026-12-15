"""The functions behind `{{ value|filter }}`."""


def upper(value):
    return None if value is None else str(value).upper()


def lower(value):
    return None if value is None else str(value).lower()


FILTERS = {"upper": upper, "lower": lower}
