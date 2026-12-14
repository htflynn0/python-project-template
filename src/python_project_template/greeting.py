"""A small example module, showing the conventions the checks enforce."""


def greet(name: str) -> str:
    """Return a greeting for someone.

    Args:
        name: Who to greet. Surrounding whitespace is ignored.

    Returns:
        The greeting, such as ``"Hello, Ada!"``.

    Raises:
        ValueError: If ``name`` is empty or only whitespace.
    """
    cleaned = name.strip()
    if not cleaned:
        msg = "name must not be empty"
        raise ValueError(msg)
    return f"Hello, {cleaned}!"
