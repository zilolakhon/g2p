#A Grapheme to Phoneme (G2P) converter for tradiitonal Uzbek

import re
from pathlib import Path

import epitran

traditional_uzbek = {
    'a': 'a',
    'b': 'b', 
    'd': 'd̪', #laminal denti-aveolar [siɸætidæ] 
    'e': 'e',
    'f': 'ɸ',
    'g': 'g',
    "g'": 'ʁ',
    'h': 'h',
    'i': 'i',
    'j': 'd͡ʒ',
    'k': 'k',
    'l': 'l', #laminal denti-aveolar [kel̪ædʒæk]
    'm': 'm',
    'n': 'n',
    'ng': 'ŋ',
    "o": 'ɒ',
    "o'": 'o',
    'p': 'p',
    'q': 'q',
    'r': 'r',
    's': 's',
    't': 't̪' ,
    'ts': 't͡s', #only in loanwords
    'u': 'u',
    'v': 'ʋ', #
    'x': 'χ',
    'y': 'j', #[jo̞ɫ̪]
    'z': 'z', 
    'sh': 'ʃ',
    'ch': 't͡ʃ', #(cho’l) [t͡ʃɵl]
    "'": 'ʔ'
}

apostrophes = {
    "’": "'",
    "ʻ": "'",
    "ʼ": "'",
    "`": "'",
    "´": "'",
}

vowels = {"a", "e", "i", "o", "o'", "u", "a'"}


vowel_exceptions = {
    'i' : {'q' : 'ɨ'},
    'i' : {'g' : 'ɨ'},
    'a' : {'k': 'ɑ'},
    'a' : {'q': 'ɑ'}
}

def normalize_word(word: str) -> str:
    w = word.strip().lower()
    for src, dst in apostrophes.items():
        w = w.replace(src, dst)
    w = re.sub(r"\s+", " ", w)
    return w

def tokenize(word: str) -> list[str]:
    """Longest-match tokenizer over Uzbek orthography + ':' length marker."""
    tokens: List[str] = []
    i = 0
    while i < len(word):
        if word[i] == ":":
            tokens.append(":")
            i += 1
            continue

        matched = False
        for g in multigraphs:
            if word.startswith(g, i):
                tokens.append(g)
                i += len(g)
                matched = True
                break

        if not matched:
            tokens.append(word[i])
            i += 1

    return tokens


def detokenize(tokens: list[str]) -> str:
    return "".join(tokens)


noun_suffixes = [
    ["l","i"],          # li
    ["l","u"],          # lu
    ["s","i","z"],      # siz
    ["l","a","r"],      # lar
    ["l","a","r","i"],  # lari
    ["n","i","ng"],     # ning 
    ["d","a"],          # da
    ["d","a","n"],      # dan
    ["d","e","k"],      # dek
    ["g","a"],          # ga
    ["k","a"],          # ka
    ["n","i"],          # ni
    ["m","o","q"],      # moq
    ["l","i","k"],      # lik
    ["ch", "a"],        #cha
    ["s", "i"],         #si
    ["ch", "i"],        #chi
    ["r","o","q"],      #roq
    ["i","y"]           #iy
]

suffixes_sorted = sorted(noun_suffixes, key=len, reverse=True)

def strip_suffix_chain(toks):
    suffix_chain = []
    while True:
        matched = None
        for suf in suffixes_sorted:
            if len(toks) >= len(suf) and toks[-len(suf):] == suf:
                matched = suf
                break
        if not matched:
            break
        toks = toks[:-len(matched)]
        suffix_chain = matched + suffix_chain
    return toks, suffix_chain

multigraphs = sorted(
    [g for g in traditional_uzbek.keys() if len(g) > 1 and g != ":"],
    key=len,
    reverse=True,
)


# (standard_suffix -> tashkent_suffix)
tashkent_conjugation = {
    'mayman': 'miman',
    'maydi': "midi",
    'maymiz': 'mimiz',
    'yapmiz': 'vommiz',
    'yapti': 'votti',
    'yapman': 'vomman'
}

tashkent_conj_sorted = sorted(tashkent_conjugation.keys(), key=len, reverse=True)

def apply_tashkent_verb_suffix(word: str) -> str:
    w = word.strip().lower()

    for suf in tashkent_conj_sorted:
        if w.endswith(suf):
            stem = w[: -len(suf)]
            return stem + g[suf]

    return w  

def apply_tashkent_rules(word: str) -> str:
    w = normalize_word(word)
    toks = tokenize(w)

    stem, suffix = strip_suffix_chain(toks)

    if stem == "go'sht":
        stem = stem.replace("go'sht", "go'sh")

    # --- stem-final -ov -> o': ---
    if len(stem) >= 2 and stem[-2:] == ["o", "v"]:
        stem = stem[:-2] + ["o'", ":"]

    # --- stem-final -ik / -iq -> u: ---
    if len(stem) >= 2 and stem[-2:] in (["i", "k"], ["i", "q"]):
        stem = stem[:-2] + ["u", ":"]

    # --- stem-final -ak -> e (drop k) ---
    if len(stem) >= 2 and stem[-2:] == ["a", "k"]:
        stem = stem[:-2] + ["e"]

    # --- stem-final consonant deletion (q/k/v/g') ---
    def last_non_length_index(ts):
        j = len(ts) - 1
        while j >= 0 and ts[j] == ":":
            j -= 1
        return j

    j = last_non_length_index(stem)
    if j >= 0 and stem[j] in {"q", "k", "v", "g'"}:
        del stem[j]

    toks = stem + suffix

    i = 0
    #lengthen o before h/q/g'
    while i < len(toks) - 1:
        if toks[i] == "o" and toks[i + 1] in {"h", "q", "g'"}:
            # avoid double-inserting
            if toks[i + 1] != ":":
                toks.insert(i + 1, ":")
                i += 2
                continue
        i += 1

    #dropping consonants
    i = 0
    while i < len(toks) - 2:
        # ovq -> oq
        if toks[i] == "o" and toks[i + 1] == "v" and toks[i + 2] == "q":
            del toks[i + 1]
            continue
        i += 1

    # ov ending -> o': (drop v, shift o -> o') 
    if len(toks) >= 2 and toks[-2:] == ["o", "v"]:
        toks = toks[:-2] + ["o'", ":"]

    # ik/-iq ending -> u:
    if len(toks) >= 2 and toks[-2:] in (["i", "k"], ["i", "q"]):
        toks = toks[:-2] + ["u", ":"]
    
    # --- word-final -ak -> e (a -> e, drop k) ---
    if len(toks) >= 2 and toks[-2:] == ["a", "k"]:
        toks = toks[:-2] + ["e"]

    # word-final consonant deletion
    def last_non_length_index(ts: list[str]) -> int:
        j = len(ts) - 1
        while j >= 0 and ts[j] == ":":
            j -= 1
        return j

    j = last_non_length_index(toks)
    if j >= 0:
        final = toks[j]
        # drop q/k/v/g' in coda
        if final in {"q", "k", "v", "g'"}:
            del toks[j]
        # drop final t after h OR sh: ... (h|sh) t -> ...
        elif final == "t" and j - 1 >= 0 and toks[j - 1] in {"h", "sh"}:
            del toks[j]
    
    return detokenize(toks)

def g2p(word: str, dialect: str = "traditional") -> str:
    """
    Convert a word to a space-separated IPA string.

    dialect:
      - "traditional": no dialect preprocessing
      - "tashkent": apply Toshkentcha rules before mapping
    """
    w = normalize_word(word)
    if dialect.lower() in {"tashkent", "toshkent", "toshkentcha", "toshkent-cha"}:
        w = apply_tashkent_rules(w)

    toks = tokenize(w)

    phonemes: list[str] = []
    for idx, tok in enumerate(toks):
        # length marker attaches to previous phoneme
        '''
        if tok == ":":
            if phonemes and not phonemes[-1].endswith("ː"):
                phonemes[-1] += "ː"
            continue
'''
        if tok not in traditional_uzbek:
            # skip unknown symbols (or raise if you prefer)
            continue

        phoneme = traditional_uzbek[tok]

        # token-based vowel exception
        if tok in vowel_exceptions and idx > 0:
            prev_tok = toks[idx - 1]
            if prev_tok in vowel_exceptions[tok]:
                phoneme = vowel_exceptions[tok][prev_tok]

        phonemes.append(phoneme)

    return " ".join(phonemes)


try:
    with open("uzbek_lemmas.txt", "r", encoding="utf-8") as f:
        words = [line.strip() for line in f if line.strip()]
except UnicodeDecodeError:
    with open("uzbek_lemmas.txt", "r", encoding="utf-16") as f:
        words = [line.strip() for line in f if line.strip()]

with open("g2p_output.txt", "w", encoding="utf-8") as out:
#    differences = 0
    for word in words:
        out.write(f"{word}\t\t{g2p(word, dialect='standard')}\t\t{g2p(word, dialect='tashkent')}\n")
#        if g2p(word, dialect = 'standard') != g2p(word, dialect = 'tashkent'): -this is to see the differences between std and tashkent
#            differences +=1
#    print(differences)


'''
- This was to evaluate and check the differences between epitran and  my g2p

epi = epitran.Epitran('uzb-Latn')
counter =0

try:
    with open("uzbek_lemmas.txt", "r", encoding="utf-8") as f:
        words = [line.strip() for line in f if line.strip()]
except UnicodeDecodeError:
    with open("uzbek_lemmas.txt", "r", encoding="utf-16") as f:
        words = [line.strip() for line in f if line.strip()]


def temp_changes(word : str):
    word = word.replace('t ̪','t̪') 
    word = word.replace('d ̪','d̪')
    word = word.replace('t ͡ ʃ','t͡ʃ')
    word = word.replace('ɡ','g') #new vs old symbol?
    word = word.replace('d ͡ ʒ','d͡ʒ')
    word = word.replace('t ͡ s','t͡s')
    return word

        for word in words:
            epitranslation = ' '.join(epi.transliterate(word))
            epitranslation = temp_changes(epitranslation)
            if epitranslation != g2p(word, dialect = 'standard'):
                print(epitranslation, '\t\t\t' ,g2p(word, dialect = 'standard'))
                counter +=1
        print (counter)
'''