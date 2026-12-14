"""Tests for python_project_template.greeting."""

import pytest

from python_project_template import greet


def test_greets_by_name() -> None:
    assert greet("Ada") == "Hello, Ada!"


def test_ignores_surrounding_whitespace() -> None:
    assert greet("  Ada \n") == "Hello, Ada!"


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_rejects_empty_names(name: str) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        greet(name)
