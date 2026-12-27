import json
from collections import Counter

import pytest

from suresilly import run, scam, telegram

ALL = json.loads((scam.STOCK / "stock.json").read_text())


@pytest.fixture
def posts(tmp_path, monkeypatch):
    monkeypatch.setattr(scam, "POSTS", tmp_path)
    monkeypatch.setattr(run, "POSTS", tmp_path)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "STATE", tmp_path)
    monkeypatch.setattr(scam, "make", lambda post, folder: post.update(reel={"seconds": 19.7}))
    return tmp_path


def show(posts, number, item, receipt="review_delivery.json"):
    folder = posts / f"20270101_{number:04d}_x"
    folder.mkdir()
    (folder / "post.json").write_text(json.dumps({"stock": item["id"], "scam": item["scam"]}))
    (folder / receipt).write_text("{}")


def test_every_reel_is_used_once_and_the_scams_take_turns(posts):
    order = []
    while scam.left():
        item = scam.left()[0]
        order.append(item)
        show(posts, len(order), item)
    assert Counter(i["id"] for i in order) == Counter(i["id"] for i in ALL)
    assert all(len({i["scam"] for i in order[n:n + 3]}) == 3 for n in range(0, 3 * min(Counter(i["scam"] for i in ALL).values()), 3))


def test_a_reel_you_never_saw_is_offered_again(posts):
    first = scam.left()[0]
    show(posts, 1, first, receipt="review.json")
    assert scam.left()[0] == first


@pytest.mark.parametrize("item", ALL, ids=lambda item: item["id"])
def test_every_stock_item_makes_a_whole_post(item, monkeypatch):
    monkeypatch.setattr(scam, "left", lambda: [item])
    post = scam.write()
    assert len(post["slides"]) == len(scam.STILLS) and all("\n" not in s["text"] for s in post["slides"])
    assert "Call 1930" in post["caption"] and "Official warning" in post["caption"] and len(post["caption"]) < 2200
    assert all(sign["label"] in post["caption"] for sign in item["signs"])
    assert (scam.STOCK / "screens" / f"{item['id']}.png").exists() and "donkey" not in post["alt"]


def test_build_makes_a_scam_post_without_the_writer(posts, monkeypatch):
    monkeypatch.setattr(run, "write_post", lambda *a: pytest.fail("no AI for a scam Reel"))
    post = run.load(run.build("scam", "", new=True))
    assert post["format"] == "scam" and post["stock_left"] == len(ALL) - 1
    card = telegram.review_card(post, "0" * 16)
    assert f"{len(ALL) - 1} more scam Reels" in card and "redo images" not in card and "🎬 Reel, 19.7s ·" not in card
    assert "Review ID" in card and "🎬 Reel, 19.7s" in card


def test_an_empty_stock_falls_back_to_the_usual_evening_post(posts, monkeypatch):
    monkeypatch.setattr(scam, "left", lambda: [])
    asked = []
    monkeypatch.setattr(run, "write_post", lambda fmt, seed: asked.append(fmt) or
                        {"format": fmt, "topic": "love", "slides": [{"text": "a line", "mood": "calm"}], "caption": "c"})
    monkeypatch.setattr(run, "draw", lambda post, folder: None)
    run.build("scam", "", new=True)
    assert asked == ["oneliner"]


@pytest.mark.parametrize("decision", ["redo", "redo_slide"])
def test_redo_makes_the_next_reel_and_asks_nothing(posts, monkeypatch, decision):
    first = run.build("scam", "", new=True)
    first_post = run.load(first)
    first = first.rename(posts / "20270101_0000_first")
    (first / "review_delivery.json").write_text("{}")
    monkeypatch.setattr(run.review, "read", lambda folder: {"token": "t", "manifest": "m", "files": {}})
    monkeypatch.setattr(run.review, "api", lambda token, op, body=None: {"state": "queued", "action": {"id": "a", "decision": decision, "slide": 1}})
    monkeypatch.setattr(run.review, "save_history", lambda *a: None)
    staged = []
    monkeypatch.setattr(run, "stage", lambda folder, parent=None: staged.append(run.load(folder)))
    monkeypatch.setattr(run.telegram, "send", lambda *a: pytest.fail("no question for a scam Reel"))
    run.act(first, "t", "a")
    assert staged[0]["stock"] != first_post["stock"] and staged[0]["scam"] != first_post["scam"]


def test_publishing_uses_the_reels_own_alt_text(posts, monkeypatch):
    folder = run.build("scam", "", new=True)
    monkeypatch.setattr(run.review, "read", lambda f: {"token": "t", "manifest": "m", "slug": f.name, "files": {"reel.mp4": "x"}})
    monkeypatch.setattr(run.review, "api", lambda *a, **k: {"state": "queued", "action": {"id": "a", "decision": "publish"}})
    monkeypatch.setattr(run.review, "save_history", lambda *a: None)
    monkeypatch.setattr(run.instagram, "permalink", lambda media: "")
    monkeypatch.setattr(run.telegram, "send", lambda *a: None)
    sent = []
    monkeypatch.setattr(run.instagram, "publish_reel", lambda *a: sent.append(a) or "1")
    run.act(folder, "t", "a")
    assert sent[0][3] == run.load(folder)["alt"] and "donkey" not in sent[0][3]
