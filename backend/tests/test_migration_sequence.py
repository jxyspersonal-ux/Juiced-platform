"""Guard the forward-only migration ledger against numbering collisions."""
import re
from collections import defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
MIGRATION_NAME = re.compile(r"(\d{4})_[a-z0-9_]+\.sql")


def migration_names():
    return sorted(path.name for path in (BACKEND / "migrations").glob("*.sql"))


def test_migration_numbers_are_well_formed_and_unique():
    names = migration_names()
    assert names, "no migrations found"
    by_number = defaultdict(list)
    for name in names:
        match = MIGRATION_NAME.fullmatch(name)
        assert match, f"unexpected migration file name: {name}"
        by_number[match.group(1)].append(name)
    collisions = {number: files for number, files in by_number.items() if len(files) > 1}
    assert not collisions, f"migration numbers used more than once: {collisions}"


def test_upgrade_instructions_list_every_migration_in_order():
    readme = (BACKEND / "README.md").read_text(encoding="utf-8")
    paragraphs = [line for line in readme.splitlines() if "forward-only SQL migrations" in line]
    assert len(paragraphs) == 1
    documented = re.findall(r"`(\d{4}_[a-z0-9_]+\.sql)`", paragraphs[0])
    assert documented == migration_names()
