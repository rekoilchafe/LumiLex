# LumiLex
 Beyond a standard rhyming dictionary to offer perfect phonic rhymes, near/slant rhymes, synonyms, related concepts, and interactive dictionary tooltips in a seamless, click-to-chain experience.

## Hindi & Marathi (हिंदी · मराठी)
Pick a language in **Language**, then type a word in Devanagari (`दिल`, `गाव`) or in English letters (`zindagi`, `paani`).

- **Perfect rhymes** match the sound at the end of the word (मंज़िल / महफ़िल / मुश्किल).
- **Near / slant rhymes** allow for vowel length, nukta and similar consonants.
- **Related concepts** returns words with a similar theme (love, nature, time…).
- Hover over any word to see its romanized spelling, part of speech and English meaning. Click a word to search from it.

The Hindi and Marathi words are in `js/lexicon-hi.js` and `js/lexicon-mr.js`, one per line: `देवनागरी|roman|meaning|pos|category`. `js/indic.js` is the rhyme engine. It doesn't need a network connection.
