"""Tests for our HashMap."""

import pytest

from core.rng import GameRandom
from ds.hash_map import HashMap, hash_key


class AlwaysCollides:
    """Every instance hashes to the same number, so all of them share one bucket."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __hash__(self) -> int:
        return 7

    def __eq__(self, other: object) -> bool:
        return isinstance(other, AlwaysCollides) and other.name == self.name


@pytest.mark.parametrize("text, expected", [("", 0x811C9DC5), ("a", 0xE40C292C), ("foobar", 0xBF9CF968)])
def test_fnv1a_matches_published_test_vectors(text: str, expected: int) -> None:
    assert hash_key(text) == expected


def test_hash_is_stable_and_non_negative() -> None:
    assert hash_key("logic") == hash_key("logic")
    assert all(hash_key(value) >= 0 for value in ("x", 0, -5, 10**12, (1, 2), 3.5))


def test_put_get_overwrite_and_len() -> None:
    skills: HashMap[str, int] = HashMap()
    skills.put("logic", 6)
    skills.put("tech", 9)
    skills.put("logic", 7)  # overwrite, not a second entry
    assert skills.get("logic") == 7 and len(skills) == 2


def test_missing_keys() -> None:
    skills: HashMap[str, int] = HashMap()
    with pytest.raises(KeyError):
        skills.get("nope")
    with pytest.raises(KeyError):
        skills.remove("nope")
    assert skills.get_or("nope", 0) == 0 and not skills.contains("nope") and "nope" not in skills


def test_remove_returns_value_and_frees_the_key() -> None:
    skills: HashMap[str, int] = HashMap.from_pairs([("a", 1), ("b", 2)])
    assert skills.remove("a") == 1
    assert len(skills) == 1 and "a" not in skills and skills.get("b") == 2


def test_collisions_in_one_bucket_head_middle_and_tail() -> None:
    mapping: HashMap[AlwaysCollides, int] = HashMap()
    keys = [AlwaysCollides(f"k{i}") for i in range(6)]
    for index, key in enumerate(keys):
        mapping.put(key, index)
    assert all(mapping.get(key) == index for index, key in enumerate(keys))
    assert mapping.remove(keys[0]) == 0          # head of the chain
    assert mapping.remove(keys[3]) == 3          # middle
    assert mapping.remove(keys[5]) == 5          # tail
    assert [mapping.get(keys[i]) for i in (1, 2, 4)] == [1, 2, 4] and len(mapping) == 3


def test_grows_and_keeps_every_entry() -> None:
    mapping: HashMap[int, int] = HashMap(bucket_count=2)
    for number in range(500):
        mapping.put(number, number * number)
    assert mapping.bucket_count > 2
    assert len(mapping) / mapping.bucket_count <= 0.75
    assert all(mapping.get(number) == number * number for number in range(500))


def test_matches_python_dict_on_random_operations() -> None:
    rng = GameRandom(11)
    ours: HashMap[str, int] = HashMap(bucket_count=2)
    reference: dict[str, int] = {}
    for step in range(4000):
        key = f"key{rng.randint(0, 60)}"
        roll = rng.randint(0, 2)
        if roll == 0:
            ours.put(key, step); reference[key] = step
        elif roll == 1 and key in reference:
            assert ours.remove(key) == reference.pop(key)
        else:
            assert ours.get_or(key, None) == reference.get(key)
        assert len(ours) == len(reference)
    assert dict(ours.items()) == reference


def test_key_order_is_repeatable_for_the_same_insertions() -> None:
    names = ["logic", "technology", "analysis", "observation", "teamwork"]
    first, second = HashMap(), HashMap()
    for name in names:
        first.put(name, 1); second.put(name, 1)
    assert first.keys() == second.keys() and sorted(first.keys()) == sorted(names)


def test_different_key_types_and_negative_numbers() -> None:
    mapping: HashMap[object, str] = HashMap()
    for key, value in [(1, "int"), (-1, "negative"), ("1", "text"), ((1, 2), "tuple"), (2.5, "float")]:
        mapping.put(key, value)
    assert [mapping.get(k) for k in (1, -1, "1", (1, 2), 2.5)] == ["int", "negative", "text", "tuple", "float"]


def test_items_values_clear_equality_and_conveniences() -> None:
    a: HashMap[str, int] = HashMap.from_pairs([("x", 1), ("y", 2)])
    b: HashMap[str, int] = HashMap()
    b["y"] = 2; b["x"] = 1
    assert a == b and a != HashMap.from_pairs([("x", 1)]) and a != HashMap.from_pairs([("x", 1), ("y", 3)])
    assert sorted(a.values()) == [1, 2] and sorted(iter(a)) == ["x", "y"] and a["x"] == 1
    assert "HashMap" in repr(a)
    a.clear()
    assert len(a) == 0 and a.keys() == []


def test_invalid_bucket_count_and_unhashable_lookup() -> None:
    with pytest.raises(ValueError):
        HashMap(0)
    assert ([1, 2] in HashMap()) is False  # a list can never be a key
