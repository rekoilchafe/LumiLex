#!/usr/bin/env python3
"""Build LumiLex's large Hindi and Marathi word lists from English Wiktionary.

Usage:  python3 tools/build_lexicon.py <cache_dir>

- Lists every page in Category:Hindi lemmas and Category:Marathi lemmas.
- Downloads their wikitext (50 pages per API call, cached in <cache_dir>).
- Keeps single Devanagari words with a usable English definition.
- Adds common verb forms (Hindi जाता/जाती/जाते, गया/गई…, Marathi जातो/जाते/जाती/जाणारा…)
  so everyday rhymes like जाती / लाती / भाती are found.
- Ranks Hindi words by a subtitle frequency list (hermitdave/FrequencyWords, MIT).
- Writes js/lexicon-hi-wikt.js and js/lexicon-mr-wikt.js.

Definitions come from Wiktionary (CC BY-SA 4.0).
"""
import json
import os
import re
import subprocess
import sys
import time

UA = "LumiLex-lexicon-builder/1.0"
API = "https://en.wiktionary.org/w/api.php"
FREQ_HI = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/hi/hi_full.txt"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LANGS = {"hi": ("Hindi", "Hindi_lemmas"), "mr": ("Marathi", "Marathi_lemmas")}
POS = {"Noun": "n", "Verb": "v", "Adjective": "adj", "Adverb": "adv", "Pronoun": "pron",
       "Conjunction": "conj", "Interjection": "intj", "Postposition": "post", "Numeral": "num",
       "Particle": "part"}
SKIP_LABELS = {"obsolete", "archaic", "dated", "historical"}
FORM_OF = re.compile(r"\{\{\s*(alt form|alternative form of|alt sp|alternative spelling of|form of|inflection of|"
                     r"plural of|feminine of|obsolete form of|misspelling of|abbreviation of|abbr of|"
                     r"synonym of|syn of|clipping of|honorific|feminine singular of|masculine plural of|"
                     r"obsolete spelling of|nonstandard spelling of|eye dialect of)\b", re.I)
DEVA_WORD = re.compile(r"^[ऀ-ॣ०-ॿ]{2,}$")


def curl_json(params):
    args = ["curl", "-s", "-G", "--retry", "4", "--retry-delay", "3", "-A", UA, API]
    for k, v in params.items():
        args += ["--data-urlencode", f"{k}={v}"]
    for attempt in range(5):
        out = subprocess.run(args, capture_output=True, text=True).stdout
        try:
            data = json.loads(out)
            if "error" in data and data["error"].get("code") == "maxlag":
                time.sleep(5)
                continue
            return data
        except json.JSONDecodeError:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("API request kept failing")


def category_members(cat, cache):
    path = os.path.join(cache, f"{cat}.json")
    if os.path.exists(path):
        return json.load(open(path))
    titles, cont = [], {}
    while True:
        d = curl_json({"action": "query", "list": "categorymembers", "cmtitle": f"Category:{cat}",
                       "cmnamespace": 0, "cmlimit": 500, "format": "json", "formatversion": 2,
                       "maxlag": 5, **cont})
        titles += [m["title"] for m in d["query"]["categorymembers"]]
        if "continue" not in d:
            break
        cont = {"cmcontinue": d["continue"]["cmcontinue"]}
        time.sleep(0.2)
    json.dump(titles, open(path, "w"), ensure_ascii=False)
    return titles


def fetch_pages(titles, cache, tag):
    path = os.path.join(cache, f"pages-{tag}.json")
    pages = json.load(open(path)) if os.path.exists(path) else {}
    todo = [t for t in titles if t not in pages]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        d = curl_json({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                       "titles": "|".join(batch), "format": "json", "formatversion": 2, "maxlag": 5})
        for p in d["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if (i // 50) % 20 == 0:
            json.dump(pages, open(path, "w"), ensure_ascii=False)
            print(f"  {tag}: {len(pages)}/{len(titles)} pages", flush=True)
        time.sleep(0.25)
    json.dump(pages, open(path, "w"), ensure_ascii=False)
    return pages


def lang_section(text, lang):
    m = re.search(r"\n==\s*%s\s*==\n(.*?)(?=\n==[^=]|\Z)" % lang, "\n" + text, re.S)
    return m.group(1) if m else None


def clean_template(body):
    parts = [p.strip() for p in body.split("|")]
    name = parts[0].lower()
    pos_args = [p for p in parts[1:] if "=" not in p]
    named = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
    if name in ("l", "m", "l-lite", "ll", "link", "mention"):
        word = pos_args[1] if len(pos_args) > 1 else ""
        alt = pos_args[2] if len(pos_args) > 2 and pos_args[2] else ""
        return alt or named.get("t", "") or word
    if name in ("w", "taxlink", "vern", "sense", "s"):
        return pos_args[0] if pos_args else ""
    if name in ("q", "qualifier", "i", "gloss", "gl", "qual"):
        return "(" + ", ".join(pos_args) + ")" if pos_args else ""
    if name in ("nb...", "nbsp"):
        return " "
    return ""


def clean_def(line):
    s = line[1:].strip()
    labels = re.findall(r"\{\{\s*(?:lb|lbl|label)\s*\|[^|}]*\|([^}]*)\}\}", s)
    if labels and SKIP_LABELS & {x.strip().lower() for x in "|".join(labels).split("|")}:
        return None
    if FORM_OF.search(s):
        return None
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->|<[^>]+>", "", s, flags=re.S)
    s = re.sub(r"\{\{\s*(?:lb|lbl|label)\s*\|[^}]*\}\}", "", s)
    for _ in range(6):  # innermost templates first
        s2 = re.sub(r"\{\{([^{}]*)\}\}", lambda m: clean_template(m.group(1)), s)
        if s2 == s:
            break
        s = s2
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = s.replace("'''", "").replace("''", "")
    s = re.sub(r"\s+", " ", s).strip(" ;:,.")
    s = re.sub(r"\(\s*\)", "", s).strip()
    if not s or len(s) < 2 or "{" in s or "}" in s:
        return None
    return s


def parse_entry(word, text, lang_name):
    sec = lang_section(text, lang_name)
    if not sec:
        return None
    for m in re.finditer(r"\n={3,5}\s*([A-Za-z ]+?)\s*={3,5}\n(.*?)(?=\n={3,5}[^=]|\Z)", "\n" + sec, re.S):
        pos = POS.get(m.group(1).strip())
        if not pos:
            continue
        defs = []
        for line in m.group(2).split("\n"):
            if line.startswith("# ") or (line.startswith("#") and len(line) > 1 and line[1] not in ":*#"):
                d = clean_def(line)
                if d and d not in defs:
                    defs.append(d)
            if len(defs) >= 3:
                break
        if defs:
            meaning = "; ".join(defs)
            if len(meaning) > 110:
                meaning = meaning[:110].rsplit(" ", 1)[0].rstrip(",;") + "…"
            return pos, meaning.replace("|", "/")
    return None


def short_gloss(meaning):
    g = re.split(r"[;,(]", meaning)[0].strip()
    return re.sub(r"^to ", "", g)


# Verb forms -----------------------------------------------------------------

IRREG_3SG = {"be": "is", "have": "has", "go": "goes", "do": "does"}


def third_person(g):
    """'go' -> 'goes', 'be liked' -> 'is liked', 'carry out' -> 'carries out'."""
    words = g.split(" ")
    w = words[0]
    if w in IRREG_3SG:
        w = IRREG_3SG[w]
    elif re.search(r"[^aeiou]y$", w):
        w = w[:-1] + "ies"
    elif re.search(r"(s|sh|ch|x|z|o)$", w):
        w += "es"
    else:
        w += "s"
    return " ".join([w] + words[1:])

HI_PFV_IRREG = {"जाना": ("गया", "गई", "गए"), "करना": ("किया", "की", "किए"), "देना": ("दिया", "दी", "दिए"),
                "लेना": ("लिया", "ली", "लिए"), "होना": ("हुआ", "हुई", "हुए"), "पीना": ("पिया", "पी", "पिए"),
                "मरना": ("मरा", "मरी", "मरे")}


def hindi_forms(lemma, meaning):
    if not lemma.endswith("ना") or len(lemma) < 3:
        return []
    stem = lemma[:-2]
    g = short_gloss(meaning)
    out = [(stem + "ता", f"{third_person(g)}, habitual (masc.) — from {lemma}"),
           (stem + "ती", f"{third_person(g)}, habitual (fem.) — from {lemma}"),
           (stem + "ते", f"{g}, habitual (plural/polite) — from {lemma}")]
    if lemma in HI_PFV_IRREG:
        m, f, p = HI_PFV_IRREG[lemma]
    elif stem.endswith(("ा", "ो", "े")):
        m, f, p = stem + "या", stem + "ई", stem + "ए"
    elif stem.endswith("ी"):
        m, f, p = stem[:-1] + "िया", stem, stem[:-1] + "िए"
    elif stem.endswith("ू"):
        m, f, p = stem[:-1] + "ुआ", stem[:-1] + "ुई", stem[:-1] + "ुए"
    else:
        m, f, p = stem + "ा", stem + "ी", stem + "े"
    out += [(m, f"past of {lemma} ‘{g}’ (masc.)", True), (f, f"past of {lemma} ‘{g}’ (fem.)", True),
            (p, f"past of {lemma} ‘{g}’ (plural)", True)]
    return out


def marathi_forms(lemma, meaning):
    if not lemma.endswith("णे") or len(lemma) < 3:
        return []
    stem = lemma[:-2]
    short = stem[:-1] + "ि" if stem.endswith("ी") else (stem[:-1] + "ु" if stem.endswith("ू") else stem)
    g = short_gloss(meaning)
    return [(short + "तो", f"{third_person(g)} (he/I, masc.) — from {lemma}"),
            (short + "ते", f"{third_person(g)} (she/I, fem.) — from {lemma}"),
            (short + "ती", f"{g} (they, fem.) — from {lemma}"),
            (short + "तात", f"{g} (they) — from {lemma}"),
            (stem + "णारा", f"one who will {g} (masc.) — from {lemma}"),
            (stem + "णारी", f"one who will {g} (fem.) — from {lemma}")]


def main():
    cache = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, ".cache")
    os.makedirs(cache, exist_ok=True)

    freq_path = os.path.join(cache, "hi_full.txt")
    if not os.path.exists(freq_path):
        subprocess.run(["curl", "-s", "-o", freq_path, FREQ_HI], check=True)
    freq = {}
    for i, line in enumerate(open(freq_path, encoding="utf-8")):
        w = line.split(" ")[0].strip()
        if w and w not in freq:
            freq[w] = i + 1

    for code, (lang_name, cat) in LANGS.items():
        print(f"{lang_name}: listing category…", flush=True)
        titles = [t for t in category_members(cat, cache) if DEVA_WORD.match(t)]
        print(f"{lang_name}: {len(titles)} single-word lemmas; fetching pages…", flush=True)
        pages = fetch_pages(titles, cache, code)

        entries = {}
        for t in titles:
            if t not in pages:
                continue
            parsed = parse_entry(t, pages[t], lang_name)
            if parsed:
                entries[t] = parsed

        # Verb forms; Hindi ones are kept only when the verb (or that form) is in common use
        forms = {}
        for lemma, (pos, meaning) in entries.items():
            if pos != "v":
                continue
            if code == "hi":
                gen = hindi_forms(lemma, meaning)
                common = any(f[0] in freq for f in gen) or lemma in freq
                for f in gen:
                    word, gloss, needs_freq = f[0], f[1], len(f) > 2
                    if not common or (needs_freq and word not in freq):
                        continue
                    forms.setdefault(word, ("v", gloss))
            else:
                for word, gloss in marathi_forms(lemma, meaning):
                    forms.setdefault(word, ("v", gloss))
        for w, v in forms.items():
            entries.setdefault(w, v)

        def rank(w):
            return freq.get(w, 999999) if code == "hi" else 999999
        lines = [f"{w}||{m}|{p}||{rank(w) if rank(w) < 999999 else ''}"
                 for w, (p, m) in sorted(entries.items(), key=lambda kv: (rank(kv[0]), kv[0]))]
        out = os.path.join(ROOT, "js", f"lexicon-{code}-wikt.js")
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(f"/* {lang_name} words and definitions from English Wiktionary (CC BY-SA 4.0), "
                     f"built by tools/build_lexicon.py. Format: word||meaning|pos||frequency rank */\n")
            fh.write(f"window.LUMILEX_{code.upper()}_WIKT = `\n" + "\n".join(l.replace("`", "'") for l in lines) + "\n`;\n")
        print(f"{lang_name}: wrote {len(lines)} entries ({len(forms)} verb forms) → {out}", flush=True)


if __name__ == "__main__":
    main()
