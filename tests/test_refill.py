import json
import shutil

import pytest

from suresilly import refill, run, scam, telegram
from suresilly.render import RenderError

STOCK = [item for item in refill.stock() if all("words" in sign for sign in item["signs"])]


def draft(item, **changes):
    return {"hook": item["hook"], "messages": item["messages"], "signs": [sign["words"] for sign in item["signs"]], **changes}


@pytest.fixture
def stock_copy(tmp_path, monkeypatch):
    shutil.copytree(scam.STOCK, tmp_path / "stock", ignore=shutil.ignore_patterns("art", "sound", "capture"))
    monkeypatch.setattr(refill, "STOCK", tmp_path / "stock")
    return tmp_path / "stock"


@pytest.mark.parametrize("item", STOCK, ids=lambda item: item["id"])
def test_every_approved_message_passes_the_rules(item):
    assert refill.faults(draft(item), item["scam"], []) == []


@pytest.mark.parametrize("changes, why", [
    ({"hook": "This opening line is far too long to fit on the screen."}, "hook length"),
    ({"messages": ["Pay at www.example.com now."]}, "message count"),
    ({"hook": "Paytm will cut your power."}, "forbidden text"),
    ({"hook": "Call nine eight seven now."}, "forbidden text"),
    ({"signs": ["not in the text", "within 2 hours.", "on his personal number now."]}, "marked words"),
    ({"signs": ["within 2 hours.", "is still showing unpaid.", "on his personal number now."]}, "sign order"),
    ({"signs": None}, "broken form"),
])
def test_the_rules_catch_a_bad_draft(changes, why):
    item = next(i for i in STOCK if i["id"] == "power-2")
    assert any(why in fault for fault in refill.faults(draft(item, **changes), "power", []))


def test_a_copy_of_a_reel_we_have_is_dropped():
    assert "too close to one we have" in refill.faults(draft(STOCK[0]), STOCK[0]["scam"], STOCK)


def test_refill_only_when_the_stock_is_low(monkeypatch):
    monkeypatch.delenv("REFILL_NOW", raising=False)
    monkeypatch.setattr(refill, "halted", lambda: False)
    monkeypatch.setattr(scam, "left", lambda: [{"scam": "power"}] * refill.LOW)
    assert refill.needed() == {}
    monkeypatch.setattr(scam, "left", lambda: [{"scam": "power"}] * 5 + [{"scam": "qr"}] * 2)
    assert refill.needed() == {"power": 2, "arrest": 7, "qr": 5}


def test_labels_are_only_ones_already_approved():
    for name in refill.facts():
        assert len(refill.labels(name)) >= 3 and not any("“" in label or "2" in label for label in refill.labels(name))


def test_write_keeps_good_drafts_and_gives_new_ids(tmp_path, monkeypatch):
    good = {"hook": "Your line stops at noon.", "messages": ["We found a fault in your electricity bill.", "Call our agent today to keep it on."],
            "signs": ["a fault in your electricity bill.", "Call our agent", "to keep it on."]}
    monkeypatch.setattr(refill, "ask", lambda name, count: [{"hook": 1}, good, good])
    monkeypatch.setattr(refill, "judge", lambda item, name: ([], ["A", "B", "C"]))
    fresh = refill.write(tmp_path, {"power": 2})  # the second copy is too close to the first
    assert len(fresh) == 1 and fresh[0]["id"] not in {item["id"] for item in refill.stock()}
    assert json.loads((tmp_path / "jobs.json").read_text()) == [{"id": fresh[0]["id"], "messages": good["messages"]}]


def test_a_dead_checker_adds_nothing_unchecked(tmp_path, monkeypatch):
    monkeypatch.setattr(refill, "ask", lambda *a: [draft(STOCK[0], hook="Something new here now.")])
    monkeypatch.setattr(refill, "faults", lambda *a: [])
    monkeypatch.setattr(refill, "judge", lambda *a: (_ for _ in ()).throw(refill.llm.LLMError("busy")))
    assert refill.write(tmp_path, {"power": 1}) == []


def test_add_takes_a_good_picture_and_refuses_a_wrong_one(tmp_path, stock_copy):
    real = next(i for i in STOCK if i["id"] == "qr-4")
    new = tmp_path / "new"
    new.mkdir()
    shutil.copy2(scam.STOCK / "screens" / "qr-4.png", new / "qr-901.png")
    shutil.copy2(scam.STOCK / "screens" / "power-2.png", new / "qr-902.png")  # another chat's picture
    (new / "new.json").write_text(json.dumps([{**real, "id": "qr-901"}, {**real, "id": "qr-902"}, {**real, "id": "qr-903"}]))
    assert [item["id"] for item in refill.add(new)] == ["qr-901"]
    ids = [item["id"] for item in json.loads((stock_copy / "stock.json").read_text())]
    assert "qr-901" in ids and "qr-902" not in ids and not (stock_copy / "screens" / "qr-902.png").exists()


def test_the_refill_message_lists_the_new_reels():
    text = telegram.refilled(STOCK[:2], 12)
    assert "2 new scam Reels" in text and "12 in stock" in text and STOCK[0]["hook"] in text


def test_a_reel_that_cannot_be_built_still_leaves_a_post(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "POSTS", tmp_path)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "STATE", tmp_path)
    monkeypatch.setattr(run, "write_post", lambda fmt, seed: {"format": fmt, "topic": "love", "slides": [{"text": "a line", "mood": "calm"}], "caption": "c"})
    told = []
    monkeypatch.setattr(run.telegram, "send", lambda text: told.append(text))

    def draw(post, folder):
        if post["format"] == "scam":
            raise RenderError("The Reel could not be made: ffmpeg")

    monkeypatch.setattr(run, "draw", draw)
    folder = run.build("scam", "", new=True)
    assert folder.name.endswith("a-line") and len(list(tmp_path.glob("2*"))) == 1 and "scam Reel" in told[0]
