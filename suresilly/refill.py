"""Keeps the scam Reel stock full with nobody involved (refill.yml runs it every day; most days it has nothing to do).

  python -m suresilly.refill write DIR    AI writes new messages, checks drop the weak ones -> DIR/new.json, DIR/jobs.json
  (stock/capture/run.sh DIR               GitHub's Mac photographs each chat in Apple's Messages app)
  python -m suresilly.refill add DIR      puts every chat with a good picture into the stock
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests

from . import llm, scam, telegram
from .run import halted, output

LOW, FULL = 10, 7  # refill when fewer than LOW Reels are left; then bring every scam back to FULL
STOCK = scam.STOCK
SYSTEM = ("You write realistic examples for short films that teach families in India to spot scams. "
          "Reply with JSON only.")
BAD = re.compile(r"https?:|www\.|[\"“”‘’*_#<>{}\[\]—–]|\d{5,}|[\U0001F000-\U0001FAFF\u2600-\u27BF]"
                 r"|\b(zero|one|two|three|four|five|six|seven|eight|nine) (zero|one|two|three|four|five|six|seven|eight|nine)\b"  # a spelled-out phone number
                 r"|\b(fake|scam|scammer|victim)\b"  # the scammer would never say so
                 r"|\b(sbi|hdfc|icici|paytm|phonepe|gpay|google|whatsapp|olx|cbi|msedcl|bses|tata|adani|anydesk|teamviewer)\b", re.I)


def facts() -> dict:
    return json.loads((STOCK / "facts.json").read_text())


def stock() -> list[dict]:
    return json.loads((STOCK / "stock.json").read_text())


def labels(name: str) -> list[str]:
    """The plain sign labels the owner approved for this scam. New Reels reuse them; AI never makes up its own."""
    seen = [sign["label"] for item in stock() if item["scam"] == name for sign in item["signs"]]
    return [label for label in dict.fromkeys(seen) if not re.search(r"[\d“”]", label)]


def needed() -> dict[str, int]:
    """How many new Reels each scam needs; empty while the stock is comfortable."""
    if halted():
        return {}
    if os.environ.get("REFILL_NOW"):
        return dict.fromkeys(facts(), 1)
    ready = [item["scam"] for item in scam.left()]
    return {} if len(ready) >= LOW else {name: FULL - ready.count(name) for name in facts() if ready.count(name) < FULL}


# ── writing ────────────────────────────────────────────────────────────────

def ask(name: str, count: int) -> list[dict]:
    fact = facts()[name]
    used = "\n".join(f"- {item['hook']}" for item in stock() if item["scam"] == name)
    prompt = f"""The scam: {fact['story']}
What the film ends on: {' '.join(fact['rule'].split())}

Write {count} different examples of this scam. Each one is a different situation, with its own reason, amount and time.
"hook": what the scammer says to the victim, as one full spoken sentence that makes this scam clear by itself. 4 to 6 short words.
"messages": exactly 3 sentences the victim gets as text messages, 4 to 9 words each, that follow from each other. {fact['needs']}

Every sentence is complete, correct, natural English, with every small word (a, the, your, is) in place, never a headline. Use only words a ten-year-old uses every day.
Amounts look like ₹4,000. No company names, personal names, phone numbers, links, emojis, quote marks or dashes.

These openings are taken, so write about something else:
{used}

Return JSON: {{"examples":[{{"hook":"","messages":["","",""]}}]}}"""
    for writer in (claude, qwen, free):  # the best one that answers today
        try:
            examples = [{"hook": stop(example["hook"]), "messages": (lines := [stop(line) for line in example["messages"]]),
                         "signs": lines} for example in writer(prompt)["examples"]]  # each sentence is one sign
            print(f"Written by {writer.__name__}.")
            return examples
        except Exception as error:
            print(f"{writer.__name__} did not write ({str(error)[:120]}).")
    raise llm.LLMError("no writer answered")


def stop(line: str) -> str:
    """End the sentence if the AI forgot to."""
    line = " ".join(line.split())
    return line if line.endswith((".", "!", "?")) else line + "."


def qwen(prompt: str) -> dict:
    """The free backup the owner picked after a blind test."""
    if not llm.key("GROQ_API_KEY"):
        raise ValueError("no GROQ_API_KEY")
    for _ in range(3):
        reply = requests.post(llm.GROQ_URL, timeout=60, headers={"Authorization": f"Bearer {llm.key('GROQ_API_KEY')}"}, json={
            "model": "qwen/qwen3.8-27b", "temperature": .8, "max_tokens": 3000, "reasoning_effort": "none",
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]})
        wait = float(reply.headers.get("retry-after") or 5)
        if reply.status_code != 429 or wait > 90:
            break
        time.sleep(wait + 1)
    if reply.status_code != 200:
        raise ValueError(f"HTTP {reply.status_code}")
    return json.loads(reply.json()["choices"][0]["message"]["content"])


def free(prompt: str) -> dict:
    return llm.chat_json(SYSTEM, prompt)[0]


def claude(prompt: str) -> dict:
    key = llm.key("ANTHROPIC_API_KEY")
    if not key:
        raise ValueError("no ANTHROPIC_API_KEY")
    reply = requests.post("https://api.anthropic.com/v1/messages", timeout=180,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                          json={"model": "claude-sonnet-5-6", "max_tokens": 8000, "system": SYSTEM,
                                "messages": [{"role": "user", "content": prompt}]})
    body = reply.json()
    if reply.status_code != 200 or body.get("stop_reason") != "end_turn":
        raise ValueError(f"HTTP {reply.status_code} {body.get('error', {}).get('message') or body.get('stop_reason')}")
    text = "".join(part["text"] for part in body["content"] if part["type"] == "text")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


# ── checking ───────────────────────────────────────────────────────────────

def faults(item: dict, name: str, others: list[dict]) -> list[str]:
    """What the rules can see: shape, length, the marked words, and whether it is new."""
    try:
        hook, messages, marks = item["hook"], item["messages"], item["signs"]
        lines = [hook, *messages]
        text = " ".join(messages)
        found = [why for why, wrong in (
            ("hook length", not 8 <= len(hook) <= 40),
            ("message count", len(messages) not in (2, 3)),
            ("message length", max(map(len, messages)) > 90 or len(text) > 175),
            ("sign count", len(marks) != 3),
            ("forbidden text", any(BAD.search(line) for line in lines)),
            ("not this scam", any(not re.search(must, text, re.I) for must in facts()[name]["must"])),
            ("marked words", any(sum(f" {m} ".count(f" {w} ") for m in messages) != 1 or text.count(w) != 1
                                 or not 2 <= len(w.split()) <= 12 for w in marks)),
        ) if wrong]
        spots = [text.find(w) for w in marks]
        if not found and any(a + len(w) > b for a, w, b in zip(spots, marks, spots[1:])):
            found.append("sign order")
        words = lambda x: set(re.findall(r"[a-z]{4,}", " ".join([x["hook"], *x["messages"]]).lower()))
        if any(o["hook"].lower() == hook.lower() or len(words(o) & words(item)) > .6 * len(words(item)) for o in others):
            found.append("too close to one we have")
        return found
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        return [f"broken form: {error!r}"[:80]]


def judge(item: dict, name: str) -> tuple[list[str], list[str]]:
    """A second AI that can only pick answers. Returns (what is wrong, the best label for each sign)."""
    text = " ".join(item["messages"])
    grammar = {"good": "Correct everyday English, as a careful native speaker would say it", "bad": "Has a missing word or a wrong verb form"}
    easy = {"good": "Everyday words. Someone with basic school English understands all of it", "bad": "Has formal, official or hard words"}
    kinds = {key: fact["story"] for key, fact in facts().items()} | {
        "other": "An honest message, or a different scam such as a bank, job, prize or parcel message"}
    tricks = {f"t{n}": label for n, label in enumerate(labels(name))} | {"none": "None of these fits"}
    pick = lambda ask, options: {"type": "choice", "instructions": ask, "criteria": options}
    answers = decide({
        **{f"grammar{n}": pick(f'Judge the grammar of this text: "{line}"', grammar) for n, line in enumerate([item["hook"], *item["messages"]])},
        **{f"easy{n}": pick(f'How easy are the words in this text? "{line}"', easy) for n, line in enumerate(item["messages"])},
        "scam": pick(f'What is this message? "{text}"', kinds),
        "hook": pick(f'Which message does this line belong to? "{item["hook"]}"', kinds),
        **{f"sign{n}": pick(f'A scam message says: "{text}" Which trick do the words "{words}" show?', tricks) for n, words in enumerate(item["signs"])}})
    sure = lambda key, option: answers[key]["probabilities"].get(option, 0)
    # Strict on purpose (measured 27 Dec 2026: the broken drafts score under .35 and .1, a few approved lines under these).
    # Dropping a fair draft costs nothing: the writer makes more.
    wrong = [f"{key} {sure(key, 'good'):.2f}" for key in answers for kind, least in (("grammar", .5), ("easy", .3))
             if key.startswith(kind) and sure(key, "good") < least]
    wrong += [f"{key} looks like {answers[key]['choice']}" for key in ("scam", "hook") if sure(key, name) < .5]
    best = [answers[f"sign{n}"]["choice"] for n in range(3)]
    wrong += [f"sign {n + 1} unclear {sure(f'sign{n}', key):.2f}" for n, key in enumerate(best) if key == "none" or sure(f"sign{n}", key) < .3]
    if len(set(best)) < 3:
        wrong.append("two signs show the same trick")
    return wrong, [tricks[key] for key in best]


def decide(questions: dict) -> dict:
    for wait in (0, 15, 30, 60):
        time.sleep(wait)
        reply = requests.post("https://generativelanguage.googleapis.com/v1beta/decisions", timeout=60,
                              headers={"x-goog-api-key": llm.key("GEMINI_API_KEY")},
                              json={"model": "gemini-decision-2", "input": "Each question shows words from a film that teaches people to spot scams.",
                                    "questions": questions})
        if reply.status_code == 200:
            body = reply.json()
            return body.get("result", body)["answers"]
        if reply.status_code != 429 and reply.status_code < 500:
            break  # waiting won't fix a refused question
    raise llm.LLMError(f"The checking model did not answer (HTTP {reply.status_code}).")


# ── the two steps the workflow calls ───────────────────────────────────────

def write(folder: Path, need: dict[str, int]) -> list[dict]:
    """Write and check until every scam has what it needs, or three rounds are over. Half a refill is still a refill."""
    fresh: list[dict] = []
    known, stop = stock(), time.monotonic() + 20 * 60  # slow AI must not eat the Mac's hour
    for name, count in need.items():
        number = max(int(item["id"].split("-")[1]) for item in known if item["scam"] == name)
        kept = 0
        for _ in range(3):
            if kept >= count or time.monotonic() > stop:
                break
            try:
                drafts = ask(name, min(8, 2 * (count - kept)))
            except Exception as error:
                print(f"{name}: no drafts this round ({str(error)[:200]})")
                continue
            for draft in drafts:
                if kept >= count:
                    break
                wrong = faults(draft, name, known + fresh)
                best: list[str] = []
                if not wrong:
                    try:
                        wrong, best = judge(draft, name)
                    except (llm.LLMError, requests.RequestException, KeyError) as error:
                        wrong = [f"not checked, so not used ({str(error)[:80]})"]
                print(f"{'dropped' if wrong else 'kept   '} {name} | {draft.get('hook') if isinstance(draft, dict) else draft} | {'; '.join(wrong)}")
                if not wrong:
                    kept, number = kept + 1, number + 1
                    fresh.append({"id": f"{name}-{number}", "scam": name, "hook": draft["hook"], "messages": draft["messages"],
                                  "signs": [{"label": label, "words": words} for label, words in zip(best, draft["signs"])]})
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "new.json").write_text(json.dumps(fresh, ensure_ascii=False, indent=1) + "\n")
    (folder / "jobs.json").write_text(json.dumps([{"id": item["id"], "messages": item["messages"]} for item in fresh], ensure_ascii=False))
    return fresh


def add(folder: Path) -> list[dict]:
    """Put every new chat whose picture passes stock/check.py into the stock."""
    added = []
    for item in json.loads((folder / "new.json").read_text()):
        picture, home = folder / f"{item['id']}.png", STOCK / "screens" / f"{item['id']}.png"
        if not picture.exists():
            print(f"{item['id']}: no picture")
            continue
        before = stock()
        shutil.copy2(picture, home)
        (STOCK / "stock.json").write_text(json.dumps([*before, item], ensure_ascii=False, indent=1) + "\n")
        done = subprocess.run([sys.executable, "check.py", item["id"]], cwd=STOCK, capture_output=True, text=True)
        print(done.stdout.strip() or done.stderr.strip()[-300:])
        if done.returncode == 0:
            added.append(item)
        else:
            (STOCK / "stock.json").write_text(json.dumps(before, ensure_ascii=False, indent=1) + "\n")
            home.unlink()
    return added


def main() -> None:
    step, folder = sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if step == "need":
        need = needed()
        output(need=json.dumps(need) if need else "")
    elif step == "write":
        if not write(folder, needed()):
            raise SystemExit("No new message passed the checks.")
    elif step == "add":
        added = add(folder)
        if not added:
            raise SystemExit("No new chat got a good picture.")
        telegram.send(telegram.refilled(added, len(scam.left())))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:
        if error.args and error.args[0]:
            output(reason=str(error)[:300])
        raise
