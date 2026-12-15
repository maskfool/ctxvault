"""The functions behind `{{ value|filter }}`."""


class Safe(str):
    """Text that must not be escaped."""


def keep_safe(function):
    """Text made from safe text is still safe."""
    def wrapped(value, *argument):
        result = function(value, *argument)
        return Safe(result) if isinstance(value, Safe) and isinstance(result, str) else result
    return wrapped


@keep_safe
def upper(value):
    return None if value is None else str(value).upper()


@keep_safe
def lower(value):
    return None if value is None else str(value).lower()


@keep_safe
def truncate(value, length):
    if value is None:
        return None
    text = str(value)
    return text if len(text) <= length else text[:length] + "…"


def default(value, fallback):
    return fallback if value is None or value == "" else value


def join(value, separator):
    return None if value is None else str(separator).join(str(item) for item in value)


def safe(value):
    return None if value is None else Safe(value)


FILTERS = {"upper": upper, "lower": lower, "truncate": truncate, "default": default, "join": join, "safe": safe}
TAKES_ARGUMENT = {"truncate", "default", "join"}
