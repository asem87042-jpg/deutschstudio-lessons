# Deutschstudio Lesson Library

The complete German **A1 curriculum** for the Deutschstudio Android app, published as static files the app downloads and caches. No server, no build step — this repository *is* the content backend.

**84 day-lessons · 420 core words · vocabulary, grammar, dialogues and listening audio for every day**

## What is Deutschstudio?

Deutschstudio is a private Android app for Arabic-speaking self-learners of German, built around one idea: a full A1 course that works offline and speaks from day one. This repo holds the entire lesson library the app serves — the full A1 level, completed in December 2026.

## Repository layout

| Path | Contents |
| --- | --- |
| `manifest.json` | Index the app downloads first: version, the day list, and a SHA-256 hash per file so the app can verify integrity before caching. |
| `days/<id>.json` | One lesson per file — vocabulary with articles and plurals, example sentences, grammar notes, a dialogue, and exercises, in the same schema as the app's bundled lessons. |
| `audio/` | Listening audio for the lessons (pronunciation at learning speed). |
| `review/<id>.txt` | Plain-text rendering of each day, written for fast human proofreading before a release. |
| `generate_lessons.py` | The generator that produces new day files (see its header for usage). |
| `tools/` | Small maintenance utilities used when publishing content updates. |

## How the app uses this repo

1. On launch (online), the app fetches `manifest.json` and compares its version with the cached one.
2. New or changed day files are downloaded and verified against the manifest hashes.
3. Everything is cached on-device, so learners can study fully offline afterwards.

## Adding lessons

```bash
export GEMINI_API_KEY=<your key>
python3 generate_lessons.py --level A1.1 --start 1 --count 3
```

Skim the generated `review/*.txt`, delete any bad `days/<id>.json`, rerun, then commit and push — the app picks the new content up on its next sync.

## License

Lesson content in this repository is licensed under the [Creative Commons Attribution 4.0 International License](LICENSE) (CC BY 4.0) — you may reuse it with attribution. The generator script is provided as-is for maintaining this library.

---

Maintained by [Asem Elfqy](https://github.com/asem87042-jpg) — independent Android developer building language-learning tools for Arabic speakers.
