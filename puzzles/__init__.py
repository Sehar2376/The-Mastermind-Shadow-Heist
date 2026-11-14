"""Puzzles: one small state machine per puzzle type, plus the clue chain that links them.

See puzzles/base.py for the shared rules and puzzles/chain.py for how rooms unlock each other.
"""

from puzzles.base import AttemptResult, Puzzle, PuzzleStatus
from puzzles.chemicals import ChemicalsPuzzle
from puzzles.cipher import CipherPuzzle
from puzzles.factory import REGISTRY, build_puzzle
from puzzles.gears import GearsPuzzle
from puzzles.keypad import KeypadPuzzle
from puzzles.ordering import OrderingPuzzle
from puzzles.password import PasswordPuzzle
from puzzles.symbols import SymbolsPuzzle
from puzzles.wires import WiresPuzzle
