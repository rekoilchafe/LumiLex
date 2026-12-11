/* LumiLex Indic rhyme engine (Hindi + Marathi)
 * Words are converted to a phoneme list (with schwa deletion), then compared
 * from the end to find perfect rhymes (shared rhyme tail) and near rhymes
 * (assonance / slant consonant matches).
 * Lexicon lines: "देवनागरी|roman|meaning|pos|category"
 */
(function () {
    const CONS = { 'क':'k','ख':'kh','ग':'g','घ':'gh','ङ':'ng','च':'ch','छ':'chh','ज':'j','झ':'jh','ञ':'ny',
        'ट':'T','ठ':'Th','ड':'D','ढ':'Dh','ण':'N','त':'t','थ':'th','द':'d','ध':'dh','न':'n',
        'प':'p','फ':'ph','ब':'b','भ':'bh','म':'m','य':'y','र':'r','ल':'l','व':'v',
        'श':'sh','ष':'Sh','स':'s','ह':'h','ळ':'L' };
    const NUKTA = { 'क':'q','ख':'x','ग':'G','ज':'z','ड':'R','ढ':'Rh','फ':'f','य':'y' };
    const IND_V = { 'अ':'a','आ':'aa','इ':'i','ई':'ii','उ':'u','ऊ':'uu','ऋ':'ri','ए':'e','ऐ':'ai','ओ':'o','औ':'au','ऑ':'O','ऍ':'e' };
    const MATRA = { 'ा':'aa','ि':'i','ी':'ii','ु':'u','ू':'uu','ृ':'ri','े':'e','ै':'ai','ो':'o','ौ':'au','ॉ':'O','ॅ':'e' };
    const HALANT = '्', ANU = 'ं', CB = 'ँ', VIS = 'ः', NUK = '़';

    const VOWELS = new Set(['a','aa','i','ii','u','uu','ri','e','ai','o','au','O']);
    const isV = p => VOWELS.has(p.replace('~', ''));

    function parseDeva(word, lang) {
        const ch = [...word.normalize('NFC')];
        const ph = [];
        for (let k = 0; k < ch.length; k++) {
            const c = ch[k];
            if (CONS[c]) {
                let lab = CONS[c];
                if (ch[k + 1] === NUK) { lab = NUKTA[c] || lab; k++; }
                ph.push({ t: 'C', v: lab });
                const n = ch[k + 1];
                if (n === HALANT) { k++; continue; }
                if (MATRA[n]) { ph.push({ t: 'V', v: MATRA[n] }); k++; }
                else ph.push({ t: 'V', v: 'a', inh: true });
            } else if (IND_V[c]) {
                ph.push({ t: 'V', v: IND_V[c] });
            } else if (MATRA[c]) {
                ph.push({ t: 'V', v: MATRA[c] });
            } else if (c === ANU || c === CB) {
                const last = ph[ph.length - 1];
                if (last && last.t === 'V') { last.v += '~'; last.inh = false; }
            } else if (c === VIS) {
                ph.push({ t: 'C', v: 'h' });
            }
        }
        return schwaDelete(ph, lang);
    }

    // Drop the silent final "a" and medial schwas in VC_CV contexts (सपना → sapnaa)
    // Marathi keeps the final "a" after a consonant cluster (युद्ध = yuddha, मित्र = mitra); Hindi drops it.
    function schwaDelete(ph, lang) {
        const vCount = ph.filter(p => p.t === 'V').length;
        const n = ph.length;
        const afterCluster = n >= 3 && ph[n - 2].t === 'C' && ph[n - 3].t === 'C';
        if (vCount > 1 && n && ph[n - 1].inh && !(lang === 'mr' && afterCluster)) ph.pop();
        for (let i = ph.length - 2; i >= 2; i--) {
            const p = ph[i];
            if (p.inh && ph[i - 1].t === 'C' && ph[i - 2].t === 'V' &&
                ph[i + 1] && ph[i + 1].t === 'C' && ph[i + 2] && ph[i + 2].t === 'V') {
                ph.splice(i, 1);
                i--;
            }
        }
        return ph.map(p => p.v);
    }

    // Romanized (Hinglish / Marathi typed in English letters)
    const R_TOK = ['chh','ksh','aa','ee','ii','oo','uu','ai','au','ou','ei','kh','gh','ch','jh','th','dh','ph','bh','sh','ny',
        'a','e','i','o','u','k','g','c','j','t','d','n','p','b','m','y','r','l','v','w','s','h','f','z','q','x'];
    const R_MAP = { ee:'ii', oo:'uu', ou:'au', ei:'e', w:'v', c:'k', x:'kh' };
    function parseRoman(word) {
        const s = word.toLowerCase().replace(/[^a-z]/g, '');
        const out = [];
        let i = 0;
        while (i < s.length) {
            const tok = R_TOK.find(t => s.startsWith(t, i));
            if (!tok) { i++; continue; }
            if (tok === 'ksh') out.push('k', 'sh');
            else out.push(R_MAP[tok] || tok);
            i += tok.length;
        }
        return out;
    }

    // Loose form: ignores vowel length, retroflex vs dental, nukta, nasalization
    const COL = { aa:'a', ii:'i', uu:'u', T:'t', D:'d', Th:'th', Dh:'dh', N:'n', L:'l', Sh:'sh', z:'j', f:'ph',
        q:'k', x:'kh', G:'g', R:'r', Rh:'r', O:'o', ny:'n', ng:'n', chh:'ch' };
    function collapse(ph) {
        const out = [];
        ph.forEach((p, i) => {
            if (p.endsWith('~')) {
                const base = p.slice(0, -1);
                out.push(COL[base] || base);
                if (i < ph.length - 1) out.push('n');
            } else out.push(COL[p] || p);
        });
        return out;
    }

    // Rhyme tail: last vowel to end (closed words), or onset consonant + final vowel (open words)
    function tailLen(ph) {
        let last = -1;
        for (let i = ph.length - 1; i >= 0; i--) if (isV(ph[i])) { last = i; break; }
        if (last < 0) return ph.length;
        if (last === ph.length - 1) return (last > 0 && !isV(ph[last - 1])) ? 2 : 1;
        return ph.length - last;
    }
    function lastVowel(ph) {
        for (let i = ph.length - 1; i >= 0; i--) if (isV(ph[i])) return ph[i];
        return null;
    }
    function commonSuffix(a, b) {
        let n = 0;
        while (n < a.length && n < b.length && a[a.length - 1 - n] === b[b.length - 1 - n]) n++;
        return n;
    }
    const syllables = ph => Math.max(1, ph.filter(isV).length);
    const tailText = ph => ph.slice(ph.length - tailLen(ph)).join('');

    // Consonant classes for slant rhymes
    const CLASS = {};
    [['T','t','th','T','Th','d','dh','D','Dh'], ['K','k','kh','g','gh','q','x','G'], ['P','p','ph','b','bh','f'],
     ['C','ch','chh','j','jh','z'], ['N','n','N','m','ny','ng'], ['S','s','sh','Sh'], ['R','r','R','Rh','l','L']]
        .forEach(([c, ...ms]) => ms.forEach(m => { CLASS[m] = c; }));
    const cls = p => CLASS[p] || p;
    const bare = v => (v ? v.replace('~', '') : v);

    // Vowel + consonant-cluster signature: बुद्ध (u·d-dh), मुक्त (u·k-t), युद्ध (u·d-dh).
    // A trailing short "a" is ignored so Marathi "buddha" and Hindi "buddh" compare the same.
    function clusterSig(ph) {
        let p = ph.slice();
        if (p.length >= 3 && p[p.length - 1] === 'a' && !isV(p[p.length - 2]) && !isV(p[p.length - 3])) p.pop();
        let i = p.length - 1, cons = [];
        while (i >= 0 && !isV(p[i])) cons.unshift(p[i--]);
        if (cons.length < 2 || i < 0) return null;
        return { v: bare(COL[bare(p[i])] || bare(p[i])), last: cls(cons[cons.length - 1]), n: cons.length };
    }

    // Returns [score, kind] for near rhymes; kind labels the result group
    function nearScore(t, e, loose, looseTail) {
        if (loose >= looseTail) return [60 + loose * 10, 'loose'];  // rhymes once length/nukta are ignored
        const a = t.ph, b = e.ph;
        if (!a.length || !b.length) return [0];
        const sa = clusterSig(a), sb = clusterSig(b);
        if (sa && sb && sa.v === sb.v && sa.last === sb.last) return [50 + (sa.n === sb.n ? 5 : 0), 'cluster'];
        const aOpen = isV(a[a.length - 1]), bOpen = isV(b[b.length - 1]);
        if (aOpen !== bOpen) return [0];
        const sameVowel = bare(lastVowel(a)) === bare(lastVowel(b));
        if (aOpen) {
            if (!sameVowel) return [0];
            const onA = a[a.length - 2], onB = b[b.length - 2];
            return [20 + (onA && onB && cls(onA) === cls(onB) ? 25 : 0), 'assonance'];
        }
        const codaA = a[a.length - 1], codaB = b[b.length - 1];
        if (sameVowel && cls(codaA) === cls(codaB)) return [40, 'slant'];
        if (sameVowel) return [15, 'assonance'];
        if (codaA === codaB) return [10, 'consonance'];
        return [0];
    }

    function parseLexicon(text, lang) {
        return text.trim().split('\n').map(l => l.trim()).filter(l => l && !l.startsWith('#')).map(line => {
            const [rawWord, roman, meaning, pos, cat] = line.split('|').map(x => (x || '').trim());
            const word = rawWord.normalize('NFC');
            const ph = parseDeva(word, lang);
            return { word, roman, meaning, pos, cat, lang, ph, col: collapse(ph) };
        });
    }

    const LEX = {};
    function lexicon(lang) {
        if (!LEX[lang]) {
            const src = lang === 'hi' ? window.LUMILEX_HI : window.LUMILEX_MR;
            const seen = new Set();
            LEX[lang] = parseLexicon(src || '', lang).filter(e => !seen.has(e.word) && seen.add(e.word));
        }
        return LEX[lang];
    }

    const isDeva = s => /[ऀ-ॿ]/.test(s);
    const normRoman = s => s.toLowerCase().replace(/[^a-z]/g, '')
        .replace(/aa+/g, 'a').replace(/ee|ii/g, 'i').replace(/oo|uu/g, 'u')
        .replace(/w/g, 'v').replace(/z/g, 'j').replace(/q/g, 'k');

    // Resolve the query: lexicon hit (Devanagari or roman) or a parsed stand-in
    function resolve(query, lang) {
        const lex = lexicon(lang);
        const q = query.trim();
        if (isDeva(q)) {
            const n = q.normalize('NFC');
            const hit = lex.find(e => e.word === n);
            if (hit) return { entry: hit, ph: hit.ph, col: hit.col, roman: false };
            const ph = parseDeva(n, lang);
            return { entry: null, ph, col: collapse(ph), roman: false };
        }
        const r = normRoman(q);
        const hit = lex.find(e => normRoman(e.roman) === r);
        if (hit) return { entry: hit, ph: hit.ph, col: hit.col, roman: false };
        const ph = parseRoman(q);
        return { entry: null, ph, col: collapse(ph), roman: true };
    }

    function search(query, lang, mode) {
        const words = query.trim().split(/\s+/);
        const target = words[words.length - 1];
        const lex = lexicon(lang);
        const t = resolve(target, lang);
        const self = t.entry ? t.entry.word : null;
        const results = [];

        if (mode === 'ml') {
            if (!t.entry) return { target, head: null, results, tail: tailText(t.ph),
                note: 'Related concepts work for words in the built-in lexicon. Try a rhyme search instead.' };
            lex.forEach(e => {
                if (e.word === self || e.cat !== t.entry.cat) return;
                results.push({ e, score: commonSuffix(t.col, e.col), tier: 'med' });
            });
            results.sort((a, b) => b.score - a.score || a.e.word.localeCompare(b.e.word, lang));
            return { target, head: t.entry, results, tail: tailText(t.ph) };
        }

        const exactTail = tailLen(t.ph);
        const looseTail = tailLen(t.col);

        lex.forEach(e => {
            if (e.word === self) return;
            const exact = t.roman ? 0 : commonSuffix(t.ph, e.ph);
            const loose = commonSuffix(t.col, e.col);
            const perfect = t.roman ? loose >= looseTail : exact >= exactTail;
            if (mode === 'rel_nry') {
                if (perfect) return;
                const [score, kind] = nearScore(t, e, loose, looseTail);
                if (!score) return;
                results.push({ e, score, kind, tier: score >= 60 ? 'high' : (score >= 30 ? 'med' : 'low') });
            } else {
                if (!perfect) return;
                const extra = t.roman ? loose - looseTail : exact - exactTail;
                results.push({ e, score: 100 + (t.roman ? loose : exact) * 10, tier: extra >= 1 ? 'high' : 'med' });
            }
        });
        results.sort((a, b) => b.score - a.score || a.e.word.localeCompare(b.e.word, lang));
        return { target, head: t.entry, results: results.slice(0, 250), tail: tailText(t.ph) };
    }

    window.LumiIndic = { search, lexicon, parseDeva, parseRoman, collapse, syllables, tailText };
})();
