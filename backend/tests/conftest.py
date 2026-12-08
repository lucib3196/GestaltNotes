from pathlib import Path

import pytest

pytest_plugins = [
    "tests.support.firebase",
    "tests.support.user",
    "tests.support.database",
    "tests.support.courses",
    "tests.support.storage",
]


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    test_root = Path(__file__).parent
    for item in items:
        level = item.path.relative_to(test_root).parts[0]
        if level in {"unit", "integration", "end2end"}:
            item.add_marker(getattr(pytest.mark, level))
