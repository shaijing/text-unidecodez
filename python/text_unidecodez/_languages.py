"""Explicit language profiles. The native trie only replaces matching text."""

import re
import unicodedata as ud
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import InitVar, dataclass, field
from functools import cache, lru_cache
from itertools import batched

from . import _native
from ._clean import Cleaning
from ._conversions import to_fullwidth

# Common exceptions to the first kMandarin reading. Users can supply more
# context-specific phrases through the same longest-prefix dictionary.
_PHRASES = {
    "重庆": "chóng qìng",
    "重新": "chóng xīn",
    "重复": "chóng fù",
    "重量": "zhòng liàng",
    "银行": "yín háng",
    "行业": "háng yè",
    "行长": "háng zhǎng",
    "银行行长": "yín háng háng zhǎng",
    "音乐": "yīn yuè",
    "乐器": "yuè qì",
    "快乐": "kuài lè",
    "长安": "cháng ān",
    "长城": "cháng chéng",
    "长大": "zhǎng dà",
    "中国": "zhōng guó",
    "你好": "nǐ hǎo",
    "重慶": "chóng qìng",
    "銀行": "yín háng",
    "音樂": "yīn yuè",
    "長安": "cháng ān",
    "长沙": "cháng shā",
    "长江": "cháng jiāng",
    "厦门": "xià mén",
    "朝阳": "cháo yáng",
    "便宜": "pián yi",
    "知道": "zhī dào",
    "觉得": "jué de",
    "睡觉": "shuì jiào",
}
_TONE_MARKS = dict.fromkeys((0x300, 0x301, 0x304, 0x30C))
_CURRENCIES = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
    "￥": "CNY",
    "₩": "KRW",
    "₹": "INR",
    "₽": "RUB",
    "₫": "VND",
    "₺": "TRY",
    "฿": "THB",
    "₱": "PHP",
    "₪": "ILS",
    "₴": "UAH",
    "₦": "NGN",
    "₿": "BTC",
    "₡": "CRC",
}
_GREEK = dict(
    zip(
        "αβγδεζηθικλμνξοπρστυφχψω",
        [
            "alpha",
            "beta",
            "gamma",
            "delta",
            "epsilon",
            "zeta",
            "eta",
            "theta",
            "iota",
            "kappa",
            "lambda",
            "mu",
            "nu",
            "xi",
            "omicron",
            "pi",
            "rho",
            "sigma",
            "tau",
            "upsilon",
            "phi",
            "chi",
            "psi",
            "omega",
        ],
        strict=True,
    )
)
_GREEK.update({"ς": "sigma", "ϕ": "phi", "ϑ": "theta", "ϵ": "epsilon"})
_GREEK.update({c.upper(): name for c, name in list(_GREEK.items())})
_RUSSIAN = dict(
    zip(
        "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
        [
            "a",
            "b",
            "v",
            "g",
            "d",
            "e",
            "yo",
            "zh",
            "z",
            "i",
            "y",
            "k",
            "l",
            "m",
            "n",
            "o",
            "p",
            "r",
            "s",
            "t",
            "u",
            "f",
            "kh",
            "ts",
            "ch",
            "sh",
            "shch",
            "",
            "y",
            "",
            "e",
            "yu",
            "ya",
        ],
        strict=True,
    )
)
_RUSSIAN.update({c.upper(): v.capitalize() for c, v in list(_RUSSIAN.items())})
_PROFILES = ("ascii", "zh", "ja", "ko", "el", "ru")
_HALF_KANA = re.compile("[｡-ﾟ]+")
_KATAKANA = str.maketrans({cp: cp - 0x60 for cp in range(0x30A1, 0x30F7)})


def currency_code(symbol: str) -> str:
    """Return a conventional currency code. Ambiguous symbols use fixed defaults."""
    try:
        return _CURRENCIES[symbol]
    except KeyError:
        raise ValueError(f"unknown currency symbol {symbol!r}") from None


def normalize_currency(txt: str) -> str:
    return str.translate(txt, str.maketrans(_CURRENCIES))


@cache
def _plain(reading):
    return ud.normalize("NFC", ud.normalize("NFD", reading).translate(_TONE_MARKS))


def _kana_table():
    result = {}
    for letters, syllables in (
        ("あいうえお", "a i u e o"),
        ("かきくけこ", "ka ki ku ke ko"),
        ("さしすせそ", "sa shi su se so"),
        ("たちつてと", "ta chi tsu te to"),
        ("なにぬねの", "na ni nu ne no"),
        ("はひふへほ", "ha hi fu he ho"),
        ("まみむめも", "ma mi mu me mo"),
        ("やゆよ", "ya yu yo"),
        ("らりるれろ", "ra ri ru re ro"),
        ("わゐゑをん", "wa i e o n"),
        ("がぎぐげご", "ga gi gu ge go"),
        ("ざじずぜぞ", "za ji zu ze zo"),
        ("だぢづでど", "da ji zu de do"),
        ("ばびぶべぼ", "ba bi bu be bo"),
        ("ぱぴぷぺぽ", "pa pi pu pe po"),
        ("ゔぁぃぅぇぉゃゅょゎゕゖっ", "vu a i u e o ya yu yo wa ka ke tsu"),
    ):
        result.update(zip(letters, syllables.split(), strict=True))
    for first, prefix in zip(
        "きしちにひみりぎじぢびぴ",
        ["ky", "sh", "ch", "ny", "hy", "my", "ry", "gy", "j", "j", "by", "py"],
        strict=True,
    ):
        for small, vowel in zip("ゃゅょ", "auo", strict=True):
            result[first + small] = prefix + vowel
    result.update(
        {
            "しぇ": "she",
            "ちぇ": "che",
            "じぇ": "je",
            "てぃ": "ti",
            "でぃ": "di",
            "とぅ": "tu",
            "どぅ": "du",
            "うぃ": "wi",
            "うぇ": "we",
            "うぉ": "wo",
            "ふぁ": "fa",
            "ふぃ": "fi",
            "ふぇ": "fe",
            "ふぉ": "fo",
            "ゔぁ": "va",
            "ゔぃ": "vi",
            "ゔぇ": "ve",
            "ゔぉ": "vo",
            "つぁ": "tsa",
            "つぃ": "tsi",
            "つぇ": "tse",
            "つぉ": "tso",
        }
    )
    for kana, syllable in list(result.items()):
        if syllable[0] in "aeiouy":
            result["ん" + kana] = "n'" + syllable
        elif syllable[0] not in "n" and kana != "っ":
            result["っ" + kana] = ("t" if syllable.startswith("ch") else syllable[0]) + syllable
    result.update({"こんにちは": "konnichiwa", "こんばんは": "konbanwa"})
    for kana, syllable in list(result.items()):
        if syllable[-1] in "aeiou":
            result[kana + "ー"] = syllable + syllable[-1]
    return result


def _prepare(text, language):
    if language == "ja":
        text = _HALF_KANA.sub(lambda m: to_fullwidth(m[0]), text)
        return ud.normalize("NFC", text).translate(_KATAKANA)
    if language == "ko":
        return ud.normalize("NFC", text)
    return text


def _compile(language, tones, separator, dictionary):
    from . import _Options

    if language == "ascii":
        return _Options(
            0, "?", None, _native._compile(dictionary.items()) if dictionary else None, False
        )
    if language == "zh":
        entries = {}
        for phrase, readings in _PHRASES.items():
            entries[phrase] = separator.join((readings if tones else _plain(readings)).split())
    elif language == "ja":
        entries = _kana_table()
    elif language == "el":
        entries = _GREEK.copy()
    elif language == "ru":
        entries = _RUSSIAN.copy()
    else:
        entries = {}
    if dictionary:
        for key, value in dictionary.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise TypeError("dictionary keys and values must be strings")
            entries[_prepare(key, language)] = value
    # Match the native Policy enum. A dictionary takes precedence over single syllables.
    capsule = _native._compile(entries.items()) if entries else None
    policy = {"ko": 6, "zh": 8 if tones else 7}.get(language, 5)
    return _Options(policy, separator, None, capsule, False)


@lru_cache(maxsize=12)
def _default_profile(language, tones, separator):
    return _compile(language, tones, separator, None)


def _profile(language, tones, separator, dictionary):
    if language not in _PROFILES:
        raise ValueError(f"language must be one of {_PROFILES}")
    if type(tones) is not bool or (tones and language != "zh"):
        raise ValueError("tones=True requires language='zh'")
    if separator is None:
        separator = " " if language in ("zh", "el") else ""
    if not isinstance(separator, str):
        raise TypeError("separator must be a str")
    if language in ("ko", "ascii") and separator:
        raise ValueError("this language does not use a separator")
    if dictionary is not None and not isinstance(dictionary, Mapping):
        raise TypeError("dictionary must be a mapping")
    if dictionary or len(separator) > 8:
        return _compile(language, tones, separator, dictionary)
    return _default_profile(language, tones, separator)


def romanize(
    txt: str,
    language: str,
    *,
    tones: bool = False,
    separator: str | None = None,
    dictionary: Mapping[str, str] | None = None,
) -> str:
    """Apply a language profile, retaining unrelated characters."""
    from . import _convert

    options = _profile(language, tones, separator, dictionary)
    return _convert(_prepare(txt, language), options)


def pinyin(
    txt: str,
    *,
    tones: bool = False,
    separator: str = " ",
    dictionary: Mapping[str, str] | None = None,
) -> str:
    return romanize(txt, "zh", tones=tones, separator=separator, dictionary=dictionary)


def kana_to_romaji(txt: str) -> str:
    return romanize(txt, "ja")


def hangul_to_roman(txt: str) -> str:
    return romanize(txt, "ko")


def greek_letter_names(txt: str, *, separator: str = " ") -> str:
    return romanize(txt, "el", separator=separator)


@dataclass(frozen=True, slots=True, kw_only=True)
class TextProcessor(Cleaning):
    """Validate a cleaning and romanization pipeline once, then reuse it."""

    language: str | None = None
    tones: bool = False
    separator: str | None = None
    dictionary: InitVar[Mapping[str, str] | None] = None
    _options: object = field(init=False, repr=False, default=None)

    def __post_init__(self, dictionary):
        Cleaning.__post_init__(self)
        if self.language is None:
            if self.tones or self.separator is not None or dictionary is not None:
                raise ValueError("set language to use tones, separator or dictionary")
        else:
            object.__setattr__(
                self, "_options", _profile(self.language, self.tones, self.separator, dictionary)
            )

    def _prepare(self, txt):
        return _prepare(Cleaning.__call__(self, txt), self.language)

    def __call__(self, txt: str) -> str:
        from . import _convert

        text = self._prepare(txt)
        return text if self._options is None else _convert(text, self._options)

    def iter(self, texts: Iterable[str]) -> Iterator[str]:
        from . import _check_texts

        _check_texts(texts)
        return map(self, texts)

    def batch(self, texts: Iterable[str], *, workers: int = 1) -> list[str]:
        from . import _batch, _check_texts, _check_workers

        _check_texts(texts)
        _check_workers(workers)
        if self._options is not None:
            return _batch(map(self._prepare, texts), self._options, workers)
        if workers == 1:
            return list(self.iter(texts))
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(self, texts))

    def batches(
        self, texts: Iterable[str], batch_size: int = 4096, *, workers: int = 1
    ) -> Iterator[list[str]]:
        from . import _check_texts, _check_workers

        _check_texts(texts)
        _check_workers(workers)
        return (self.batch(chunk, workers=workers) for chunk in batched(texts, batch_size))
