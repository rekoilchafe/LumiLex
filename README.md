# LumiLex
 Beyond a standard rhyming dictionary to offer perfect phonic rhymes, near/slant rhymes, synonyms, related concepts, and interactive dictionary tooltips in a seamless, click-to-chain experience.

## Hindi & Marathi (हिंदी · मराठी)
Pick a language in **Language**, then type a word in Devanagari (`दिल`, `गाव`) or in English letters (`zindagi`, `paani`).

- **Perfect rhymes** match the sound at the end of the word (मंज़िल / महफ़िल / मुश्किल).
- **Near / slant rhymes** are grouped by how they match: sound-alike, cluster slant (बुद्ध · मुक्त · युद्ध: the same vowel before a similar consonant cluster), slant, assonance and consonance.
- **Related concepts** returns words with a similar theme (love, nature, time…).
- Hover over any word to see its romanized spelling, part of speech and English meaning. Click a word to search from it.

There are two word lists for each language:
- **Hand-picked lyric words** in `js/lexicon-hi.js` and `js/lexicon-mr.js`. These always appear first.
- **About 19,000 Hindi and 7,800 Marathi words** in `js/lexicon-hi-wikt.js` and `js/lexicon-mr-wikt.js`, built from English Wiktionary. They include common verb forms such as जाती / लाती / भाती (Hindi) and जातो / जाती / जाणारा (Marathi). Hindi words are ranked by how often they appear in film subtitles ([FrequencyWords](https://github.com/hermitdave/FrequencyWords), MIT). The page loads these lists only when you choose Hindi or Marathi.

To rebuild the Wiktionary lists, run `python3 tools/build_lexicon.py <cache-folder>`.

Definitions from [Wiktionary](https://en.wiktionary.org/) are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The hand-picked words are in `js/lexicon-hi.js` and `js/lexicon-mr.js`, one per line: `देवनागरी|roman|meaning|pos|category`. `js/indic.js` is the rhyme engine. It doesn't need a network connection.
