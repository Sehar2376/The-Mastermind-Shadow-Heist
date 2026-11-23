"""The clue ledger: every planted clue exists, comes before its payoff, and says how players misread it."""

import json

import pytest

import settings
from story.campaign import load_campaign
from story.ledger import Mention, load_ledger, ordinal, problems, resolve

LEDGER = load_ledger()
CAMPAIGN = load_campaign()


def test_the_ledger_matches_the_story_text_exactly():
    assert problems(CAMPAIGN) == []


def test_every_clue_has_plants_a_payoff_and_both_readings():
    assert len(LEDGER) >= 18 and len({c.clue_id for c in LEDGER}) == len(LEDGER)
    for clue in LEDGER:
        assert clue.plants and clue.payoff and clue.clue and len(clue.misread_as) > 5 and len(clue.meaning) > 10
        assert clue.misread_as != clue.meaning


@pytest.mark.parametrize("clue", LEDGER, ids=lambda c: c.clue_id)
def test_each_clue_is_planted_before_it_pays_off(clue):
    for mention in clue.plants:
        assert ordinal(mention.where, CAMPAIGN) <= ordinal(clue.payoff.where, CAMPAIGN), mention
    assert any(ordinal(m.where, CAMPAIGN) < ordinal(clue.payoff.where, CAMPAIGN) for m in clue.plants)


def test_the_ledger_protects_every_strong_clue_the_story_already_had():
    ids = {c.clue_id for c in LEDGER}
    for needed in ("password_words", "caesar_three", "twenty_missing", "take_your_time", "drift_is_stable", "whitlock_unsent",
                   "hales_call_sign", "mias_drawing", "stopped_clock", "ames_badge", "the_missing_photograph"):
        assert needed in ids


def test_the_whitlock_contradiction_is_a_planted_clue_and_is_unchanged():
    clue = next(c for c in LEDGER if c.clue_id == "whitlock_unsent")
    assert "unsent" in clue.clue
    assert "last thing Samuel ever gave me" in resolve("scene:l22_professor_story", CAMPAIGN)
    assert "Run." in resolve("arrive:2.2:terminal", CAMPAIGN)


def test_noahs_question_is_deliberately_left_open():
    clue = next(c for c in LEDGER if c.clue_id == "noah_lowfield")
    assert clue.open_on_purpose and "does NOT say" in clue.meaning
    assert sum(1 for c in LEDGER if c.open_on_purpose) == 1


def test_a_broken_ledger_is_caught(tmp_path):
    data = json.loads(settings.STORY_DIR.joinpath("clue_ledger.json").read_text(encoding="utf-8"))
    data["clues"][0]["payoff"]["text"] = "a sentence nobody ever wrote"
    data["clues"][1]["plants"][0]["where"] = "scene:no_such_scene"
    data["clues"][2]["plants"] = [{"where": "scene:l33_final_vault", "text": "Samuel told me to run"}]    # a plant AFTER the payoff? same place
    data["clues"][3]["plants"] = [{"where": "ending", "text": "Now he asks what you need"}]               # the ending comes after the payoff
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    found = problems(CAMPAIGN, path)
    assert any("does not contain" in p for p in found) and any("no such place" in p for p in found)
    assert any("AFTER its payoff" in p for p in found)


def test_resolve_and_ordinal_reject_unknown_places():
    with pytest.raises(KeyError):
        resolve("scene:nope", CAMPAIGN)
    with pytest.raises(KeyError):
        ordinal("scene:nope", CAMPAIGN)
    assert Mention("ending", "x").where == "ending"
    assert ordinal("scene:fb_emma_recruit", CAMPAIGN) < ordinal("arrive:2.2:chambers", CAMPAIGN) < ordinal("scene:rec_log_311", CAMPAIGN) \
        < ordinal("scene:l33_final_vault", CAMPAIGN) < ordinal("ending", CAMPAIGN)
