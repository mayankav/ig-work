import json

import pytest

from suresilly import instagram, review, run


def make_post(folder, count=2):
    (folder / "slides").mkdir(parents=True)
    for n in range(1, count + 1):
        (folder / "slides" / f"{n:02d}.jpg").write_bytes(f"slide {n}".encode())
    (folder / "contact_sheet.png").write_bytes(b"sheet")
    (folder / "caption.txt").write_text("caption\n")
    slides = [{"text": f"line {n}", "mood": "calm", "pose": "sitting"} for n in range(1, count + 1)]
    (folder / "post.json").write_text(json.dumps({"format": "list", "topic": "love", "slides": slides}))
    return folder


def test_prepare_then_read_round_trip(tmp_path):
    post = make_post(tmp_path / "20260911_0800_x")
    record = review.prepare(post)
    assert review.read(post) == record
    assert review.slide_urls(record) == [
        f"https://media.suresilly.com/slides/20260911_0800_x/reviews/{record['token']}/slides/0{n}.jpg" for n in (1, 2)]


def test_read_refuses_a_changed_post(tmp_path):
    post = make_post(tmp_path / "p")
    review.prepare(post)
    (post / "slides" / "01.jpg").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        review.read(post)


def test_prepare_refuses_a_published_post(tmp_path):
    post = make_post(tmp_path / "p")
    (post / "published.json").write_text("{}")
    with pytest.raises(ValueError, match="already on Instagram"):
        review.prepare(post)


def test_api_refuses_a_bad_token():
    with pytest.raises(ValueError):
        review.api("not-a-token", "status")


def test_format_rotation():
    assert run.format_for("2026-09-11_2000") == "scam"
    mornings = {run.format_for("2026-09-11_0800"), run.format_for("2026-09-12_0800")}
    assert mornings == {"list", "story"}
    assert run.format_for("") == "list"


def test_slugify():
    assert run.slugify("[[things]] that feel like home, even far away") == "things-that-feel-like-home-even"


def test_prune_removes_only_old_dated_folders(tmp_path):
    for name in ("20200101_0800_old", "29990101_0800_new", "CNAME-folder"):
        (tmp_path / name).mkdir()
    run.prune(tmp_path, 14)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["29990101_0800_new", "CNAME-folder"]


def test_redraw_changes_only_the_named_poses(tmp_path, monkeypatch):
    post = make_post(tmp_path / "p", count=3)
    monkeypatch.setattr(run, "draw", lambda data, folder: (folder / "post.json").write_text(json.dumps(data)))
    run.redraw(post, [2, 9])
    after = json.loads((post / "post.json").read_text())["slides"]
    assert [s["pose"] for s in after][0::2] == ["sitting", "sitting"]
    assert after[1]["pose"] != "sitting" and [s["text"] for s in after] == ["line 1", "line 2", "line 3"]
    with pytest.raises(ValueError, match="nothing to redo"):
        run.redraw(post, [7])


def test_halt_file_stops_a_build(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "STATE", tmp_path)
    (tmp_path / "HALT").write_text("")
    assert run.build("list", "") is None


def test_instagram_carousel_publish_writes_the_receipt(tmp_path, monkeypatch):
    post = make_post(tmp_path / "p")
    monkeypatch.setenv("IG_USER_ID", "1")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGAAtoken")
    calls = []

    def fake(method, url, **params):
        calls.append((method, url.rsplit("/", 1)[-1], params))
        if method == "GET":
            return {"status_code": "FINISHED"}
        if url.endswith("media_publish"):
            return {"id": "17900000000000001"}
        return {"id": f"c{len(calls)}"}

    monkeypatch.setattr(instagram, "_call", fake)
    media = instagram.publish(post, ["https://a/1.jpg", "https://a/2.jpg"], "hello")
    assert media == "17900000000000001"
    assert json.loads((post / "published.json").read_text())["media_id"] == media
    assert not (post / "publication_pending.json").exists()
    carousel = [p for m, u, p in calls if p.get("media_type") == "CAROUSEL"]
    assert carousel and carousel[0]["caption"] == "hello"
    # a second call returns the same post and makes no new calls
    count = len(calls)
    assert instagram.publish(post, ["https://a/1.jpg"], "hello") == media and len(calls) == count


def test_instagram_refuses_after_an_unfinished_attempt(tmp_path):
    post = make_post(tmp_path / "p")
    (post / "publication_pending.json").write_text("{}")
    with pytest.raises(instagram.InstagramError, match="Check Instagram"):
        instagram.publish(post, ["https://a/1.jpg"], "hi")



def test_a_reel_is_part_of_the_frozen_post_and_has_a_hosted_url(tmp_path):
    post = make_post(tmp_path / "20260911_2000_x", count=1)
    assert review.reel_url(review.prepare(post)) == ""
    (post / "reel.mp4").write_bytes(b"video")
    record = review.prepare(post)
    assert review.reel_url(record).endswith(f"/reviews/{record['token']}/reel.mp4")
    (post / "reel.mp4").write_bytes(b"another video")
    with pytest.raises(ValueError, match="changed"):
        review.read(post)


def test_instagram_reel_publish_asks_for_a_reel_on_the_grid(tmp_path, monkeypatch):
    post = make_post(tmp_path / "p", count=1)
    monkeypatch.setenv("IG_USER_ID", "1")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGAAtoken")
    calls = []

    def fake(method, url, **params):
        calls.append((method, url.rsplit("/", 1)[-1], params))
        if method == "GET":
            return {"status_code": "FINISHED"}
        if url.endswith("media_publish"):
            return {"id": "17900000000000002"}
        return {"id": "c1"}

    monkeypatch.setattr(instagram, "_call", fake)
    media = instagram.publish_reel(post, "https://a/reel.mp4", "hello")
    assert media == "17900000000000002"
    container = calls[0][2]
    assert (container["media_type"], container["video_url"], container["share_to_feed"], container["caption"]) == (
        "REELS", "https://a/reel.mp4", "true", "hello")
    assert json.loads((post / "published.json").read_text())["media_id"] == media
    count = len(calls)
    assert instagram.publish_reel(post, "https://a/reel.mp4", "hello") == media and len(calls) == count

class Reply:
    def __init__(self, status, body):
        self.status_code, self.body, self.text = status, body, json.dumps(body)

    def json(self):
        return self.body


def fake_graph(monkeypatch, refuse=None, live=None):
    """Stub requests for the Graph API. `refuse(data)` may return an error message for a container POST;
    `live` is Instagram's reply when asked, after posting, which images carry alt text."""
    monkeypatch.setenv("IG_USER_ID", "1")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGAAtoken")
    sent = []

    def request(method, url, timeout=None, data=None, params=None):
        sent.append((method, url.rsplit("/", 1)[-1], data or params))
        if method == "GET" and not params["fields"].startswith("status_code"):
            return live or Reply(200, {})
        if method == "GET":
            return Reply(200, {"status_code": "FINISHED"})
        if url.endswith("media_publish"):
            return Reply(200, {"id": "17900000000000001"})
        if refuse and refuse(data):
            return Reply(400, {"error": {"message": refuse(data), "code": 100}})
        return Reply(200, {"id": f"c{len(sent)}"})

    monkeypatch.setattr(instagram.requests, "request", request)
    return sent


def test_alt_text_goes_on_each_carousel_child_and_not_the_parent(tmp_path, monkeypatch):
    # after posting, Instagram shows alt text on only one of the two slides
    sent = fake_graph(monkeypatch, live=Reply(200, {"children": {"data": [{"id": "c1", "alt_text": "x"}, {"id": "c2"}]}}))
    alts = [instagram.alt_text(text) for text in ("a short [[title]]", "you said,\n[[i missed you]].")]
    assert alts == ["a short title. A small green donkey is in the corner.",
                    "you said, i missed you. A small green donkey is in the corner."]
    post = make_post(tmp_path / "p")
    instagram.publish(post, ["https://a/1.jpg", "https://a/2.jpg"], "hello", alts)
    posts = [data for method, _, data in sent if method == "POST"]
    children = [data for data in posts if data.get("is_carousel_item") == "true"]
    assert [child["alt_text"] for child in children] == alts
    parent = [data for data in posts if data.get("media_type") == "CAROUSEL"]
    assert len(parent) == 1 and "alt_text" not in parent[0]
    assert all("alt_text" not in data for _, name, data in sent if name == "media_publish")
    assert sent[-1][2]["fields"] == "children{alt_text}"
    assert json.loads((post / "published.json").read_text())["alt_text"] == "1/2"


def test_a_refused_alt_text_is_dropped_and_the_post_still_goes_out(tmp_path, monkeypatch):
    sent = fake_graph(monkeypatch, refuse=lambda data: "alt_text" in data and "(#100) Invalid parameter")
    post = make_post(tmp_path / "p", count=1)
    assert instagram.publish(post, ["https://a/1.jpg"], "hi", ["words. A small green donkey is in the corner."])
    first, retry = [data for method, name, data in sent if method == "POST" and name == "media"]
    assert first["alt_text"] and "alt_text" not in retry and retry["caption"] == first["caption"] == "hi"
    assert json.loads((post / "published.json").read_text())["alt_text"] == "0/1"
    # a refusal that has nothing to do with alt text still fails, after one try without it
    sent = fake_graph(monkeypatch, refuse=lambda data: "The image URL could not be fetched")
    with pytest.raises(instagram.InstagramError, match="could not be fetched"):
        instagram.publish(make_post(tmp_path / "q", count=1), ["https://a/1.jpg"], "hi", ["words."])
    assert [("alt_text" in data) for _, _, data in sent] == [True, False]


def test_a_reel_sends_alt_text_and_still_goes_out_if_refused(tmp_path, monkeypatch):
    sent = fake_graph(monkeypatch, live=Reply(200, {"alt_text": "x"}))
    post = make_post(tmp_path / "p", count=1)
    assert instagram.publish_reel(post, "https://a/reel.mp4", "hi", "words. A small green donkey is in the corner.")
    reel = [data for method, name, data in sent if method == "POST" and name == "media"]
    assert len(reel) == 1 and reel[0]["media_type"] == "REELS" and reel[0]["alt_text"].startswith("words.")
    assert sent[-1][2]["fields"] == "alt_text"
    assert json.loads((post / "published.json").read_text())["alt_text"] == "1/1"
    sent = fake_graph(monkeypatch, refuse=lambda data: "alt_text" in data and "(#100) Invalid parameter")
    post = make_post(tmp_path / "q", count=1)
    assert instagram.publish_reel(post, "https://a/reel.mp4", "hi", "words.")
    first, retry = [data for method, name, data in sent if method == "POST" and name == "media"]
    assert "alt_text" in first and "alt_text" not in retry and retry["media_type"] == "REELS"
    assert json.loads((post / "published.json").read_text())["alt_text"] == "0/1"


def scripted(monkeypatch, publish=(), status=(), media=(), newest=None):
    """Instagram answering from a script: each list is used up in order, then everything works."""
    monkeypatch.setenv("IG_USER_ID", "1")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGAAtoken")
    sent, queue = [], {"publish": list(publish), "status": list(status), "media": list(media)}
    good = {"publish": Reply(200, {"id": "171"}), "status": Reply(200, {"status_code": "FINISHED"}), "media": Reply(200, {"id": "c1"})}

    def request(method, url, timeout=None, data=None, params=None):
        if method == "GET" and "timestamp" in params["fields"]:
            return Reply(200, {"data": [newest] if newest else []})
        if method == "GET" and not params["fields"].startswith("status_code"):
            return Reply(200, {})
        kind = "status" if method == "GET" else "publish" if url.endswith("media_publish") else "media"
        sent.append((kind, data))
        answer = queue[kind].pop(0) if queue[kind] else good[kind]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(instagram.requests, "request", request)
    return sent


LOST = instagram.requests.ConnectionError("https://graph?access_token=IGAAtoken")
BUSY = Reply(500, {"error": {"message": "try later", "code": 2}})
STATUS = {name: Reply(200, {"status_code": name, "status": f"{name}: 2207001"}) for name in ("ERROR", "FINISHED", "PUBLISHED")}


def reel(tmp_path):
    post = make_post(tmp_path / "p", count=1)
    return post, lambda: instagram.publish_reel(post, "https://a/reel.mp4", "hi", "words.")


def test_a_reel_survives_hiccups_before_it_is_live(tmp_path, monkeypatch):
    post, go = reel(tmp_path)
    sent = scripted(monkeypatch, media=[LOST, BUSY], status=[BUSY, LOST])
    assert go() == "171" and [kind for kind, _ in sent].count("publish") == 1


def test_a_reel_instagram_could_not_process_is_uploaded_once_more(tmp_path, monkeypatch):
    post, go = reel(tmp_path)
    sent = scripted(monkeypatch, status=[STATUS["ERROR"]])
    assert go() == "171"
    assert ["alt_text" in data for kind, data in sent if kind == "media"] == [True, False]
    (post / "published.json").unlink()
    scripted(monkeypatch, status=[STATUS["ERROR"], STATUS["ERROR"]])
    with pytest.raises(instagram.InstagramError, match="ERROR: 2207001"):
        go()
    assert not (post / "publication_pending.json").exists()


def test_a_lost_publish_answer_never_posts_twice(tmp_path, monkeypatch):
    post, go = reel(tmp_path)
    now = instagram.datetime.now(instagram.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")
    sent = scripted(monkeypatch, publish=[LOST], status=[STATUS["FINISHED"], STATUS["PUBLISHED"]], newest={"id": "172", "timestamp": now})
    assert go() == "172" and [kind for kind, _ in sent].count("publish") == 1
    assert json.loads((post / "published.json").read_text())["media_id"] == "172"


def test_an_old_post_is_never_taken_for_the_new_one(tmp_path, monkeypatch):
    post, go = reel(tmp_path)
    scripted(monkeypatch, publish=[LOST], status=[STATUS["FINISHED"], STATUS["PUBLISHED"]],
             newest={"id": "9", "timestamp": "2026-12-01T00:00:00+0000"})
    with pytest.raises(instagram.InstagramError, match="may or may not be live"):
        go()
    assert (post / "publication_pending.json").exists()  # so nothing posts it again by itself


def test_publishing_is_tried_again_while_instagram_still_holds_the_reel(tmp_path, monkeypatch):
    post, go = reel(tmp_path)
    sent = scripted(monkeypatch, publish=[BUSY, BUSY])
    assert go() == "171" and [kind for kind, _ in sent].count("publish") == 3
    (post / "published.json").unlink()
    scripted(monkeypatch, publish=[BUSY] * 3)
    with pytest.raises(instagram.InstagramError, match="try later"):
        go()
    assert not (post / "publication_pending.json").exists()  # a later approve may try again


def test_errors_never_carry_the_token(tmp_path, monkeypatch, capsys):
    _, go = reel(tmp_path)
    scripted(monkeypatch, media=[LOST] * 9)
    with pytest.raises(instagram.InstagramError) as caught:
        go()
    assert "IGAAtoken" not in str(caught.value) + capsys.readouterr().out


def test_the_review_service_is_asked_again_only_where_that_is_safe(monkeypatch):
    monkeypatch.setenv("REVIEW_WINDOW_URL", "https://x")
    monkeypatch.setenv("REVIEW_WINDOW_SECRET", "s")
    calls = []

    def flaky(request, timeout):
        calls.append(request.full_url)
        raise TimeoutError("slow")

    monkeypatch.setattr(review.urllib.request, "urlopen", flaky)
    for operation, tries in (("status", 3), ("complete", 3), ("claim", 1), ("register", 1)):
        calls.clear()
        with pytest.raises(OSError):
            review.api("a" * 16, operation)
        assert len(calls) == tries


def test_a_failed_alt_text_check_never_fails_a_live_post(tmp_path, monkeypatch):
    fake_graph(monkeypatch, live=Reply(400, {"error": {"message": "(#100) Tried accessing nonexisting field"}}))
    post = make_post(tmp_path / "p", count=1)
    assert instagram.publish(post, ["https://a/1.jpg"], "hi", ["words."]) == "17900000000000001"
    assert json.loads((post / "published.json").read_text())["alt_text"].startswith("unknown: ")


def test_register_falls_back_to_the_plain_preview(tmp_path, monkeypatch):
    post = make_post(tmp_path / "20260911_0800_x")
    (post / "post.json").write_text(json.dumps({"format": "list", "topic": "love", "caption": "c",
                                                "slides": [{"text": "hook"}, {"text": "two"}]}))
    review.prepare(post)
    sent = []

    def api(token, operation, body=None):
        if operation == "register":
            sent.append(body)
            if "photos" in body:
                raise ValueError("The review service refused register: Invalid preview")
            return {"state": "waiting", "message_id": 5}
        return {"state": "waiting"}

    monkeypatch.setattr(run, "wait_for_hosting", lambda record: None)
    monkeypatch.setattr(run.review, "api", api)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    run.register(post)
    assert len(sent) == 2 and "photos" not in sent[1] and "Review ID:" in sent[1]["caption"]
    assert sent[1]["resources"].startswith("📝 Slides")


def test_note_why_records_area_then_refines_with_cause_and_slide(tmp_path, monkeypatch):
    post = make_post(tmp_path / "20260913_0800_x", count=4)
    monkeypatch.setattr(run, "POSTS", tmp_path)
    monkeypatch.setattr(run, "STATE", tmp_path / "state")
    monkeypatch.setattr(run, "WATCHLIST", tmp_path / "docs" / "craft-watchlist.md")
    token = review.prepare(post)["token"]
    assert run.note_why(token, "line") == ("a line was off", 1)
    assert run.note_why(token, "line.preachy") == ("preachy or advice-y", 1)
    assert run.note_why(token, "slide3") == ("slide 3", 0)
    text = run.WATCHLIST.read_text()
    assert text.count("\n- ") == 1 and "· line.preachy · preachy or advice-y · 20260913_0800_x · “line 1” · slide 3" in text
    # a typed shorthand resolves to the same cause and counts as the second time
    assert run.note_why(token, "PREACHY ") == ("preachy or advice-y", 2)
    # unsure keeps the area
    assert run.note_why(token, "hook") == ("slide 1 didn't pull me in", 1)
    assert run.note_why(token, "hook.unsure") == ("slide 1 didn't pull me in", 1)
    # free text is kept as the owner's words
    reason, count = run.note_why(token, "the joke\nlanded flat | honestly")
    assert (reason, count) == ("the joke landed flat | honestly", 1) and "· other · the joke landed flat" in run.WATCHLIST.read_text()


def test_note_why_survives_an_unknown_token(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "POSTS", tmp_path)
    monkeypatch.setattr(run, "STATE", tmp_path / "state")
    monkeypatch.setattr(run, "WATCHLIST", tmp_path / "w.md")
    assert run.note_why("0123456789abcdef", "hook.slow") == ("took too long to say what it's about", 1)
    assert "0123456789abcdef" in run.WATCHLIST.read_text()


def test_threads_posts_the_slide_with_its_line_and_topic(monkeypatch):
    from suresilly import threads
    monkeypatch.setenv("THREADS_USER_ID", "7")
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "THtoken")
    monkeypatch.setattr(threads.time, "sleep", lambda s: None)
    sent, statuses = [], iter(["IN_PROGRESS", "FINISHED"])

    def request(method, url, timeout=None, data=None, params=None):
        sent.append((method, url.rsplit("/", 1)[-1], data or params))
        if method == "GET" and params["fields"] == "permalink":
            return Reply(200, {"permalink": "https://www.threads.com/@suresilly/post/abc"})
        if method == "GET":
            return Reply(200, {"status": next(statuses)})
        return Reply(200, {"id": "c9" if url.endswith("/threads") else "18000000000000009"})

    monkeypatch.setattr(threads.requests, "request", request)
    post = {"topic": "being kind to yourself", "slides": [{"text": "you did [[enough]] today."}]}
    assert threads.publish(post, "https://m/01.jpg") == ("18000000000000009", "https://www.threads.com/@suresilly/post/abc")
    container = sent[0][2]
    assert (container["media_type"], container["image_url"], container["text"], container["topic_tag"]) == (
        "IMAGE", "https://m/01.jpg", "you did enough today.", "Self Love")
    assert [s[1] for s in sent] == ["threads", "c9", "c9", "threads_publish", "18000000000000009"]


def test_threads_names_an_expired_token(monkeypatch):
    from suresilly import threads
    monkeypatch.setattr(threads.requests, "request",
                        lambda *a, **k: Reply(400, {"error": {"message": "Session has expired", "code": 190}}))
    with pytest.raises(threads.ThreadsError, match="docs/threads.md"):
        threads.publish({"slides": [{"text": "x"}]}, "https://m/01.jpg")


def test_echo_puts_a_one_liner_on_threads_once_and_never_raises(tmp_path, monkeypatch):
    post_dir = make_post(tmp_path / "20260913_2000_x", count=1)
    (post_dir / "published.json").write_text(json.dumps({"media_id": "1"}))
    record = {"slug": post_dir.name, "token": "0123456789abcdef", "files": {"slides/01.jpg": "d"}}
    post = {"format": "oneliner", "slides": [{"text": "a line"}]}
    calls = []
    monkeypatch.setattr(run.threads, "publish", lambda p, url: calls.append(url) or ("55", "https://www.threads.com/p"))

    assert run.echo(post_dir, post, record) is None  # no Threads secrets: off
    monkeypatch.setenv("THREADS_USER_ID", "7")
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "THtoken")
    assert run.echo(post_dir, {**post, "format": "list"}, record) is None  # carousels stay on Instagram
    assert run.echo(post_dir, post, record) == {"id": "55", "link": "https://www.threads.com/p"}
    assert run.echo(post_dir, post, record) == {"id": "55", "link": "https://www.threads.com/p"}
    assert calls == [f"https://media.suresilly.com/slides/{post_dir.name}/reviews/0123456789abcdef/slides/01.jpg"]

    other = make_post(tmp_path / "20260914_2000_y", count=1)
    (other / "published.json").write_text(json.dumps({"media_id": "2"}))
    monkeypatch.setattr(run.threads, "publish", lambda p, url: (_ for _ in ()).throw(RuntimeError("Threads is down")))
    assert run.echo(other, post, {**record, "slug": other.name}) == {"error": "Threads is down"}
    assert json.loads((other / "published.json").read_text())["media_id"] == "2"


def test_tokens_renew_only_what_is_a_week_old_and_never_print_it(monkeypatch, capsys):
    from datetime import datetime, timezone
    from suresilly import tokens
    listing = json.dumps([{"name": "IG_ACCESS_TOKEN", "updatedAt": "2026-08-31T08:43:12Z"},
                          {"name": "THREADS_ACCESS_TOKEN", "updatedAt": "2026-09-13T05:50:13Z"},
                          {"name": "GROQ_API_KEY", "updatedAt": "2026-01-01T00:00:00Z"}])
    saved = []

    def gh(*args, stdin=None):
        if args[:2] == ("secret", "list"):
            return listing
        saved.append((args, stdin))
        return ""

    monkeypatch.setattr(tokens, "_gh", gh)
    assert tokens.due(datetime(2026, 9, 14, tzinfo=timezone.utc)) == ["IG_ACCESS_TOKEN"]
    assert tokens.due(datetime(2026, 9, 21, tzinfo=timezone.utc)) == ["IG_ACCESS_TOKEN", "THREADS_ACCESS_TOKEN"]

    monkeypatch.setenv("SECRETS_PAT", "pat")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGAAold")
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "THold")
    asked = []
    monkeypatch.setattr(tokens.requests, "get", lambda url, params, timeout: asked.append((url, params)) or
                        Reply(200, {"access_token": "NEWTOKEN", "expires_in": 5184000}))
    monkeypatch.setattr(tokens, "due", lambda: ["IG_ACCESS_TOKEN", "THREADS_ACCESS_TOKEN"])
    assert tokens.keep_alive() == []
    assert [p["grant_type"] for _, p in asked] == ["ig_refresh_token", "th_refresh_token"]
    assert saved == [(("secret", "set", "IG_ACCESS_TOKEN"), "NEWTOKEN"), (("secret", "set", "THREADS_ACCESS_TOKEN"), "NEWTOKEN")]
    assert "NEWTOKEN" not in capsys.readouterr().out


def test_tokens_report_a_refusal_and_leave_other_tokens_alone(monkeypatch):
    from suresilly import tokens
    monkeypatch.setenv("SECRETS_PAT", "pat")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "EAAfacebooktoken")  # not an Instagram-login token: skipped
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "THold")
    monkeypatch.setattr(tokens, "due", lambda: ["IG_ACCESS_TOKEN", "THREADS_ACCESS_TOKEN"])
    monkeypatch.setattr(tokens, "_gh", lambda *a, **k: pytest.fail("nothing should be saved"))
    monkeypatch.setattr(tokens.requests, "get", lambda url, params, timeout:
                        Reply(400, {"error": {"message": "Session has expired", "code": 190}}))
    assert tokens.keep_alive() == [("THREADS_ACCESS_TOKEN", "Meta said HTTP 400: Session has expired")]
    monkeypatch.delenv("SECRETS_PAT")
    assert tokens.keep_alive() == []


def test_token_trouble_says_what_happened_what_to_do_and_what_silence_does():
    from suresilly import telegram
    text = telegram.token_trouble([("THREADS_ACCESS_TOKEN", "Meta said HTTP 400: Session has expired")])
    plain = text.split("<blockquote")[0]
    assert "<b>Threads:</b> The token has expired" in plain and "HTTP" not in plain
    assert "What you can do:" in text and "If you do nothing:" in text and "Meta said HTTP 400" in text  # raw, folded
    assert "Threads can't post until a new token is made" in text  # an expired token is not "carries on"
    busy = telegram.token_trouble([("IG_ACCESS_TOKEN", "Meta said HTTP 500: try later")])
    assert "posting carries on" in busy and "The next run tries again" in busy


def test_a_broken_key_renewer_is_reported_not_crashed(monkeypatch):
    from suresilly import tokens
    monkeypatch.setenv("SECRETS_PAT", "pat")
    monkeypatch.setattr(tokens, "due", lambda: (_ for _ in ()).throw(RuntimeError("GitHub refused `gh secret list`: 401")))
    assert tokens.keep_alive() == [("SECRETS_PAT", "GitHub refused `gh secret list`: 401")]
