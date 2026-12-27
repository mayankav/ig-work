# Scam Reel stock

The daily job needs only this folder, Python (numpy, scipy, Pillow) and ffmpeg. No AI, no Mac.
`refill.yml` keeps it full by itself: AI writes, checks drop the weak ones, GitHub's Mac takes the pictures.

- `python -m suresilly.run build --format scam` (from the repo) makes the next unused one, with caption and preview pictures.
- `python build.py power-2 out.mp4` makes one finished Reel (19.7 s).
- `python check.py` checks every screen: all words present, three signs found, clock and camera there.
- `python sheet.py power out.png` shows one scam's chats on one picture.

| File | What it holds |
|---|---|
| `stock.json` | opening line, messages, three signs |
| `screens/` | real pictures of Apple's Messages app |
| `art/`, `sound/` | the approved animations and their sound |
| `facts.json` | the official rule, closing line, source, caption lines and hashtags for each scam |

Adding by hand (rarely needed): on a Mac with Xcode, put a `jobs.json` (`[{"id": "...", "messages": ["..."]}]`) in a folder and run `bash capture/run.sh FOLDER`.
It types each message into a simulator's Messages app and photographs the side that receives it. Nothing is sent to anyone.
A new kind of scam needs its own animation in `art/`, its sound, and an entry in `facts.json` with an official source.
