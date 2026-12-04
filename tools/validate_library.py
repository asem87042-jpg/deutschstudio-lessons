#!/usr/bin/env python3
"""Strict validator for the Deutschstudio lesson library.
Run from the repo root: python3 tools/validate_library.py
Exits non-zero on any problem. Keeps bad content from reaching every user:
the app silently falls back to per-user generated lessons when a library day
fails its checks, which breaks the unified curriculum."""
import json, hashlib, re, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
problems = []
man = json.loads((root/"manifest.json").read_text(encoding="utf-8"))
days = sorted((root/"days").glob("*.json"), key=lambda p: int(p.stem))
entries = {e["id"]: e for e in man["days"]}
if [int(p.stem) for p in days] != list(range(1, len(days)+1)):
    problems.append("day ids are not sequential from 1")
if set(entries) != {int(p.stem) for p in days}:
    problems.append("manifest ids do not match day files")

def norm_title(t): return re.sub(r"\s+", " ", re.sub(r"^tag\s+\d+\s*:\s*", "", t.strip().lower()))

titles, taught, reading_titles = {}, [], {}
CANON_KEYS = ["level","title","subtitle","description","focus","objectives","vocabulary","dialogues",
              "reading","culture","grammar","translations","listening","writing","model","checkpoint",
              "vocabQuiz","comprehension","trueFalse","review","id"]
for p in days:
    raw = p.read_bytes(); d = json.loads(raw.decode("utf-8")); n = int(p.stem)
    e = entries.get(n)
    if e:
        if e["sha256"] != hashlib.sha256(raw).hexdigest(): problems.append(f"day {n}: sha256 mismatch with manifest")
        if e["title"] != d["title"]: problems.append(f"day {n}: manifest title != file title")
        if e["level"] != d["level"]: problems.append(f"day {n}: manifest level != file level")
    if list(d.keys()) != CANON_KEYS: problems.append(f"day {n}: keys differ from canonical shape: {list(d.keys())}")
    if d["id"] != n: problems.append(f"day {n}: id field mismatch")
    nt = norm_title(d["title"])
    if nt in titles: problems.append(f"day {n}: duplicate normalized title with day {titles[nt]}")
    titles[nt] = n
    if len(d["vocabulary"]) != 5: problems.append(f"day {n}: vocabulary != 5")
    if len(d["dialogues"]) != 5: problems.append(f"day {n}: dialogues != 5")
    ex = {v[2] for v in d["vocabulary"] if isinstance(v, list) and len(v) > 2}
    if len(ex) < 4: problems.append(f"day {n}: distinct vocab examples < 4")
    for v in d["vocabulary"]:
        w = str(v[0]).split(",")[0].strip()
        if w in taught: problems.append(f"day {n}: target word already taught: {w}")
        taught.append(w)
    def check_quiz(q, where):
        if isinstance(q, dict) and q.get("options") and q.get("answer") not in q["options"]:
            problems.append(f"day {n}: answer not in options ({where})")
    for q in d["grammar"]["quizzes"]: check_quiz(q, "grammar")
    for q in d["vocabQuiz"]: check_quiz(q, "vocabQuiz")
    for q in d["review"]["quiz"]: check_quiz(q, "review")
    check_quiz(d["listening"]["quiz"], "listening"); check_quiz(d["comprehension"], "comprehension")
    if not isinstance(d["listening"]["script"], str): problems.append(f"day {n}: listening.script not a string")
    if not isinstance(d["writing"], str) or not isinstance(d["checkpoint"], str):
        problems.append(f"day {n}: writing/checkpoint not strings")
    def check_ar(obj, where):
        # v6: every quiz element must carry Arabic mirrors of its fields.
        if isinstance(obj, dict):
            if "question" in obj:
                q = obj.get("questionAr")
                if not isinstance(q, str) or not q.strip():
                    problems.append(f"day {n}: missing/empty questionAr ({where})")
            if "statement" in obj:
                s = obj.get("statementAr")
                if not isinstance(s, str) or not s.strip():
                    problems.append(f"day {n}: missing/empty statementAr ({where})")
            if "options" in obj:
                o, oa = obj["options"], obj.get("optionsAr")
                if not isinstance(oa, list) or len(oa) != len(o):
                    problems.append(f"day {n}: optionsAr length != options length ({where})")
                elif any(not isinstance(x, str) or not x.strip() for x in oa):
                    problems.append(f"day {n}: empty entry in optionsAr ({where})")
            for k, v in obj.items(): check_ar(v, f"{where}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj): check_ar(v, f"{where}[{i}]")
    check_ar(d, "day")
    # --- Audit 2026-12-01: extra rules for error classes the checks above miss ---
    def check_all_quizzes(obj, where):
        # Any quiz-shaped dict anywhere (not just the sections listed above):
        # its answer must be one of its options, options unique and non-empty.
        if isinstance(obj, dict):
            if isinstance(obj.get("options"), list) and "answer" in obj:
                opts = obj["options"]
                if not opts or any(not isinstance(x, str) or not x.strip() for x in opts):
                    problems.append(f"day {n}: empty option ({where})")
                if len(set(opts)) != len(opts):
                    problems.append(f"day {n}: duplicate options ({where})")
                if obj["answer"] not in opts:
                    problems.append(f"day {n}: answer not in options ({where})")
            for k, v in obj.items(): check_all_quizzes(v, f"{where}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj): check_all_quizzes(v, f"{where}[{i}]")
    check_all_quizzes(d, "day")
    for i, t in enumerate(d["trueFalse"]):
        if not isinstance(t, dict) or not isinstance(t.get("answer"), bool):
            problems.append(f"day {n}: trueFalse[{i}] answer is not a boolean")
        elif not str(t.get("statement", "")).strip() or not str(t.get("statementAr", "")).strip():
            problems.append(f"day {n}: trueFalse[{i}] missing statement/statementAr")
    for i, v in enumerate(d["vocabulary"]):
        if not re.search(r"\(.+\)\s*$", str(v[1])):
            problems.append(f"day {n}: vocabulary[{i}] gloss not in 'english (arabic)' format: {v[1]!r}")
    rt = d["reading"]["title"]
    if rt in reading_titles:
        problems.append(f"day {n}: reading title duplicates day {reading_titles[rt]}: {rt!r}")
    reading_titles[rt] = n
    # --- Real audio (v10): manifest "audio" entries, when a day declares them ---
    # Shape is always validated; when the MP3 files are present locally under
    # audio/, their bytes must also hash to the declared sha256. File names are
    # day-NN-listening.mp3 and day-NN-dialogue-K.mp3 (K sequential from 1), and
    # the dialogue-file count must equal the day's dialogue count, because the
    # app maps dialogue K to day-NN-dialogue-K.mp3.
    audio = e.get("audio") if e else None
    if audio is not None:
        if not isinstance(audio, list) or not audio:
            problems.append(f"day {n}: manifest audio is not a non-empty list")
        else:
            seen_audio, dialogue_files = set(), 0
            for a in audio:
                if not isinstance(a, dict) or set(a.keys()) != {"file", "sha256"}:
                    problems.append(f"day {n}: audio entry must have exactly file+sha256 keys: {a!r}")
                    continue
                fname, fsha = a["file"], a["sha256"]
                m = re.fullmatch(rf"day-{n:02d}-(listening|reading|dialogue-(\d+))\.mp3", fname) if isinstance(fname, str) else None
                if not m:
                    problems.append(f"day {n}: audio file name off-pattern: {fname!r}")
                    continue
                if fname in seen_audio:
                    problems.append(f"day {n}: duplicate audio file declared: {fname}")
                seen_audio.add(fname)
                if not isinstance(fsha, str) or not re.fullmatch(r"[0-9a-f]{64}", fsha):
                    problems.append(f"day {n}: audio sha256 is not 64 lowercase hex for {fname}")
                if m.group(1).startswith("dialogue"):
                    dialogue_files += 1
                    if int(m.group(2)) != dialogue_files:
                        problems.append(f"day {n}: dialogue audio files not sequential from 1 at {fname}")
                local = root/"audio"/fname
                if local.is_file() and isinstance(fsha, str) and re.fullmatch(r"[0-9a-f]{64}", fsha):
                    if hashlib.sha256(local.read_bytes()).hexdigest() != fsha:
                        problems.append(f"day {n}: audio sha256 mismatch with audio/{fname}")
            if f"day-{n:02d}-listening.mp3" not in seen_audio:
                problems.append(f"day {n}: audio declared but day-{n:02d}-listening.mp3 missing")
            if dialogue_files != len(d["dialogues"]):
                problems.append(f"day {n}: audio dialogue files ({dialogue_files}) != dialogues ({len(d['dialogues'])})")
print(f"checked {len(days)} days, {len(taught)} target words, manifest v{man['version']}")
if problems:
    print("PROBLEMS:"); [print(" -", x) for x in problems]; sys.exit(1)
print("OK - library is valid")

