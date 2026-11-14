"""Hash map (key -> value), built from scratch with separate chaining.

How it works:
    * An array of "buckets". Each bucket is a chain (linked list) of entries.
    * A key is turned into a number by a hash function, and the number picks a
      bucket: index = hash % bucket_count. Keys that land in the same bucket
      ("a collision") simply sit in the same chain.
    * When the map gets too full (entries / buckets > MAX_LOAD_FACTOR) the
      bucket array doubles and every entry is moved to its new bucket
      ("rehashing"). That keeps chains short.

Hash function: text keys use FNV-1a (a simple, well-known 32-bit hash); whole
numbers are mixed with a multiply. Any other key type falls back to Python's
built-in hash(). Python randomises its text hashes on every run, so using our
own function for text and numbers keeps the ORDER of keys() the same on every
run, which makes saved games, tests and demos repeatable. The order is
deterministic but it is NOT insertion order.

Complexity (n = entries, b = buckets; load factor n / b stays at or below 0.75):
    put, get, remove, contains   Time O(1) on average. Worst case O(n) when
                                 every key collides into one chain.
    put that triggers a resize   Time O(n) once, which averages out to O(1)
                                 per put (amortised), like a growing array.
    keys, values, items, clear   Time O(n + b).
    Space                        O(n + b).

Used in Mastermind: The Shadow Heist for character skills, mission requirements, inventory
and clues, and as the adjacency table inside ds.Graph.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterator
from typing import Generic, TypeVar

import settings

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")
T = TypeVar("T")

# FNV-1a, 32-bit version. These are the published constants of the algorithm.
_FNV_OFFSET_BASIS = 0x811C9DC5
_FNV_PRIME = 0x01000193
_MASK_32 = 0xFFFFFFFF
_INT_MIXER = 0x9E3779B1  # odd constant that spreads nearby integers across buckets


def hash_key(key: Hashable) -> int:
    """Turn a key into a non-negative 32-bit number. O(length of key) for text, O(1) otherwise."""
    if isinstance(key, str):
        value = _FNV_OFFSET_BASIS
        for byte in key.encode("utf-8"):
            value ^= byte
            value = (value * _FNV_PRIME) & _MASK_32
        return value
    if isinstance(key, int):
        return ((key & _MASK_32) * _INT_MIXER) & _MASK_32
    return hash(key) & _MASK_32


class _Entry(Generic[K, V]):
    """One key/value pair inside a bucket's chain."""

    __slots__ = ("key", "value", "next")

    def __init__(self, key: K, value: V) -> None:
        self.key = key
        self.value = value
        self.next: _Entry[K, V] | None = None


class HashMap(Generic[K, V]):
    """A dictionary written from scratch."""

    def __init__(self, bucket_count: int = settings.HASHMAP_INITIAL_BUCKETS) -> None:
        if bucket_count < 1:
            raise ValueError("HashMap needs at least one bucket.")
        self._buckets: list[_Entry[K, V] | None] = [None] * bucket_count
        self._size = 0

    # --- Main operations ---------------------------------------------------------
    def put(self, key: K, value: V) -> None:
        """Store a value under a key, replacing any old value. O(1) average."""
        index = hash_key(key) % len(self._buckets)
        entry = self._buckets[index]
        last: _Entry[K, V] | None = None
        while entry is not None:
            if entry.key == key:
                entry.value = value  # key already present: replace
                return
            last = entry
            entry = entry.next

        new_entry = _Entry(key, value)
        if last is None:
            self._buckets[index] = new_entry
        else:
            last.next = new_entry  # append at the tail of the chain
        self._size += 1
        if self._size / len(self._buckets) > settings.HASHMAP_MAX_LOAD_FACTOR:
            self._resize(len(self._buckets) * settings.HASHMAP_GROWTH_FACTOR)

    def get(self, key: K) -> V:
        """Return the value for a key. Raises KeyError if missing. O(1) average."""
        entry = self._find(key)
        if entry is None:
            raise KeyError(key)
        return entry.value

    def get_or(self, key: K, default: T) -> V | T:
        """Return the value for a key, or `default` if it is missing. O(1) average."""
        entry = self._find(key)
        return default if entry is None else entry.value

    def remove(self, key: K) -> V:
        """Delete a key and return its value. Raises KeyError if missing. O(1) average."""
        index = hash_key(key) % len(self._buckets)
        entry = self._buckets[index]
        previous: _Entry[K, V] | None = None
        while entry is not None:
            if entry.key == key:
                if previous is None:
                    self._buckets[index] = entry.next
                else:
                    previous.next = entry.next
                self._size -= 1
                return entry.value
            previous = entry
            entry = entry.next
        raise KeyError(key)

    def contains(self, key: K) -> bool:
        """True if the key is stored. O(1) average."""
        return self._find(key) is not None

    def clear(self) -> None:
        """Remove everything, keeping the current bucket count. O(b)."""
        self._buckets = [None] * len(self._buckets)
        self._size = 0

    # --- Looking at everything ----------------------------------------------------
    def items(self) -> list[tuple[K, V]]:
        """All (key, value) pairs in a repeatable order. O(n + b)."""
        pairs: list[tuple[K, V]] = []
        for head in self._buckets:
            entry = head
            while entry is not None:
                pairs.append((entry.key, entry.value))
                entry = entry.next
        return pairs

    def keys(self) -> list[K]:
        """All keys in a repeatable order. O(n + b)."""
        return [key for key, _ in self.items()]

    def values(self) -> list[V]:
        """All values, in the same order as keys(). O(n + b)."""
        return [value for _, value in self.items()]

    @property
    def bucket_count(self) -> int:
        """Current number of buckets (for tests and the demo)."""
        return len(self._buckets)

    # --- Python conveniences -------------------------------------------------------
    def __len__(self) -> int:
        return self._size

    def __contains__(self, key: object) -> bool:
        try:
            return self.contains(key)  # type: ignore[arg-type]
        except TypeError:  # unhashable key can never be stored
            return False

    def __getitem__(self, key: K) -> V:
        return self.get(key)

    def __setitem__(self, key: K, value: V) -> None:
        self.put(key, value)

    def __iter__(self) -> Iterator[K]:
        return iter(self.keys())

    def __eq__(self, other: object) -> bool:
        """Equal when both hold the same keys with the same values. O(n)."""
        if not isinstance(other, HashMap):
            return NotImplemented
        if len(self) != len(other):
            return False
        return all(other.contains(key) and other.get(key) == value for key, value in self.items())

    __hash__ = None  # type: ignore[assignment]  # mutable, so not hashable

    def __repr__(self) -> str:
        return "HashMap({" + ", ".join(f"{k!r}: {v!r}" for k, v in self.items()) + "})"

    @classmethod
    def from_pairs(cls, pairs: list[tuple[K, V]]) -> HashMap[K, V]:
        """Build a map from (key, value) pairs. O(n) average."""
        result: HashMap[K, V] = cls()
        for key, value in pairs:
            result.put(key, value)
        return result

    # --- Internals ---------------------------------------------------------------------
    def _find(self, key: K) -> _Entry[K, V] | None:
        entry = self._buckets[hash_key(key) % len(self._buckets)]
        while entry is not None:
            if entry.key == key:
                return entry
            entry = entry.next
        return None

    def _resize(self, new_bucket_count: int) -> None:
        """Move every entry into a bigger bucket array. O(n + b)."""
        old_pairs = self.items()
        self._buckets = [None] * new_bucket_count
        self._size = 0
        for key, value in old_pairs:
            index = hash_key(key) % new_bucket_count
            new_entry = _Entry(key, value)
            tail = self._buckets[index]
            if tail is None:
                self._buckets[index] = new_entry
            else:
                while tail.next is not None:
                    tail = tail.next
                tail.next = new_entry
            self._size += 1
