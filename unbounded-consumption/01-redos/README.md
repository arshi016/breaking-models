# Lab 01: A safety filter that freezes its own server (ReDoS)

In the session, a phone froze on a 29-character message. Here you run the same bug on your own laptop.

Time: about 10 minutes. Cost: $0. No key, no website, nothing to install: only Python 3.

## The story

Chai Company's intern adds a filter: "a message may only contain words and spaces". The regex:

```
^(\w+\s?)*$
```

| Piece | Meaning |
|---|---|
| `^` … `$` | from the start to the end of the text |
| `\w+` | a word: one or more letters |
| `\s?` | maybe one space |
| `( … )*` | repeat as many times as you like |

The space is optional, so `aaaa` can be split into words in many ways: `aaaa`, `aaa|a`, `aa|aa`, `a|a|a|a`…
When the text ends with `!`, nothing matches, and the engine tries **every** split before it says no.
One more letter doubles the number of splits.

## Run it

```bash
python3 redos.py
```

| What you see | Meaning |
|---|---|
| Old regex: the time doubles with each letter | 20 letters: ~0.1 s. 26 letters: ~6 s. 40 letters: days |
| Fixed regex: always about 0.01 ms | `^(\w\s?)*$` reads each character once |
| Same answer? yes | The fix accepts and rejects exactly the same texts |

The script stops by itself once one check takes over 5 seconds. Your numbers depend on your laptop.

## Try it yourself

```bash
python3 redos.py "hello chai lover"            # normal text: instant for both
python3 redos.py "aaaaaaaaaaaaaaaaaaaaaa!"      # 22 letters and a !: watch the old regex
```

Then change the regexes at the top of `redos.py`:

1. Try `^[\w\s]*$`. Is it fast? Does it still give the same answers? (Hint: try `"a  b"`, two spaces.)
2. Try `^(a+)+b$` on `aaaa…a` with no `b`. Same problem?
3. Which piece makes a regex dangerous? Look for a `+` or `*` **inside** a group that is itself repeated.

## What to take away

- A filter is code. A slow filter is a denial of service you wrote yourself.
- Avoid nested repeats like `(\w+\s?)*`, or use an engine that doesn't backtrack (RE2, Rust's `regex`, Go's `regexp`).
- Real cases: Cloudflare's global outage (July 2, 2019) and vLLM's tool-call parser (CVE-2025-48887).

Chai Company is fictional. Built for the Breaking Models session "One Tiny Prompt, One Giant Bill" (Nov 28, 2026).
