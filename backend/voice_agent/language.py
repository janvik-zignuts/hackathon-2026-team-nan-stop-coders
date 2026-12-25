"""Notices replies in another language than English, only when it is quite sure.

It compares small function words, which technical terms, names and code do not contain.
Accents and grammar play no role. The speech recognition only knows English, so spoken
sentences in another language often arrive as odd English words: this check then finds
nothing, and that is why the model looks at every reply too.
"""

import re

MIN_WORDS = 5
SURE = 0.75

# Words that are common in the language and rare in English text
_OTHER = {
    "hi": "hai hain nahi nahin kya aur mein main mera meri mujhe humne maine tha thi "
    "kiya karna karke karta karte hota hoti lekin kyunki kyonki yeh woh ek bahut bohot "
    "matlab apna apne unhone iska uska wala liye saath phir abhi",
    "es": "el los las una pero porque que está estoy para con muy tengo trabajo como "
    "cuando también nosotros hacer hice",
    "fr": "le les une mais parce que je suis avec dans pour très nous vous avons est "
    "sont des du j'ai c'est",
    "de": "der die das und aber weil ich bin mit für nicht wir haben eine einen ist "
    "sind auch habe sehr",
    "pt": "uma mas porque não estou para com muito tenho trabalho quando também nós "
    "fazer foi",
}
_OTHER_WORDS = {code: frozenset(words.split()) for code, words in _OTHER.items()}
_ENGLISH = frozenset(
    "the a an and or but so because of to in on at for with from by as is are was were "
    "be been do did does have has had i me my we our you your it its this that these "
    "those they there what which who how when where can could would will not no yes if "
    "then than about into just very also only".split()
)
_FOREIGN_LETTER = re.compile(
    r"[\u0400-\u04ff\u0590-\u06ff\u0900-\u0dff\u0e00-\u0e7f\u3040-\u30ff"
    r"\u4e00-\u9fff\uac00-\ud7af]"
)


def confidence_not_english(text: str) -> float:
    """From 0 (English, or no idea) to 1 (surely another language)."""
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return 0.0
    if len(letters) >= 8:
        foreign = sum(bool(_FOREIGN_LETTER.match(char)) for char in letters)
        if foreign / len(letters) >= 0.5:
            return 1.0
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text.lower())
    if len(words) < MIN_WORDS:
        return 0.0
    english = sum(word in _ENGLISH for word in words)
    other = max(sum(word in known for word in words) for known in _OTHER_WORDS.values())
    # Few small words of any language: a list of terms or a piece of code
    if other < 3 or other / len(words) < 0.2:
        return 0.0
    return other / (other + english)


def is_surely_not_english(text: str) -> bool:
    return confidence_not_english(text) >= SURE
