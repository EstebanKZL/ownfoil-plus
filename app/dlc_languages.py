"""Language packs and commentary in languages nobody here uses.

Some games sell each extra language as a DLC of its own - a language pack, a voice-over
or audio pack, the in-game commentary of a football game in another language. Counted
as missing, they keep a game from ever being complete for someone who will never play
in those languages. Settings > Library lets the admin choose the languages in use
(`library.management.dlc_languages`); a DLC that is plainly such a pack in another
language is then left out of what is missing, and Files lists the ones already in the
library so they can be deleted.

The catalogue has no field for this, so the DLC's name says it: the name must read as a
language pack (in English or one of the other catalogue languages) *and* name exactly
one language. Anything less certain - "International Voice Pack", a pack naming two
languages, a bundle "with Language Pack" - is an ordinary DLC and still counts.
"""
import re
import time
import unicodedata

# The languages the setting offers, in this order (the page names each one in the
# reader's own language).
LANGUAGES = ('en', 'es', 'fr', 'de', 'it', 'pt', 'nl', 'ru', 'ja', 'ko', 'zh',
             'pl', 'ar', 'tr', 'cs', 'sv', 'da', 'no', 'fi', 'uk', 'hu', 'el', 'th')

# What the name of such a pack says it is (accents removed, lower case).
_PACK = re.compile(
    r"language\s*(pack|dlc)|languages?\s*pack|in-?game\s*commentary|\bcommentary\b"
    r"|voice[\s-]*over\s*pack|voice\s*pack|audio\s*pack|\bdubbing\b"
    r"|paquete\s+de\s+(idioma|voces)|pack\s+de\s+(idioma|voces|langue)|comentarios?\s+en\s+el\s+juego"
    r"|version\s+en\s+langue|pack\s+de\s+voix|commentaires?"
    r"|sprachpaket|sprachausgabe|\bkommentar"
    r"|pacchetto\s+(lingua|linguistico|voci)|telecronaca"
    r"|pacote\s+de\s+(idioma|vozes)|narracao")

# Words naming each language, in the catalogue's languages (accents removed). A longer
# phrase is looked for before the words inside it ("latin american spanish").
_WORDS = {
    'en': ('english', 'ingles', 'anglais', 'englisch', 'inglese'),
    'es': ('latin american spanish', 'castilian spanish', 'spanish', 'espanol', 'castellano',
           'castilian', 'espagnol', 'spanisch', 'spagnolo', 'espanhol'),
    'fr': ('french', 'frances', 'francais', 'franzosisch', 'francese', 'frances'),
    'de': ('german', 'aleman', 'allemand', 'allemande', 'deutsch', 'deutsche', 'tedesco', 'alemao'),
    'it': ('italian', 'italiano', 'italien', 'italienisch'),
    'pt': ('brazilian portuguese', 'portuguese', 'portugues', 'portugais', 'portugiesisch',
           'portoghese', 'brazilian'),
    'nl': ('dutch', 'neerlandes', 'holandes', 'neerlandais', 'niederlandisch', 'olandese', 'flemish'),
    'ru': ('russian', 'ruso', 'russe', 'russisch', 'russo'),
    'ja': ('japanese', 'japones', 'japonais', 'japanisch', 'giapponese'),
    'ko': ('korean', 'coreano', 'coreen', 'koreanisch'),
    'zh': ('simplified chinese', 'traditional chinese', 'chinese simplified', 'chinese traditional',
           'chinese', 'chino', 'chinois', 'chinesisch', 'cinese', 'mandarin', 'cantonese'),
    'pl': ('polish', 'polaco', 'polonais', 'polnisch', 'polacco'),
    'ar': ('arabic', 'arabe', 'arabisch', 'arabo'),
    'tr': ('turkish', 'turco', 'turc', 'turkisch'),
    'cs': ('czech', 'checo', 'tcheque', 'tschechisch', 'ceco'),
    'sv': ('swedish', 'sueco', 'suedois', 'schwedisch', 'svedese'),
    'da': ('danish', 'danes', 'danois', 'danisch', 'danese'),
    'no': ('norwegian', 'noruego', 'norvegien', 'norwegisch', 'norvegese'),
    'fi': ('finnish', 'finlandes', 'finnois', 'finnisch', 'finlandese'),
    'uk': ('ukrainian', 'ucraniano', 'ukrainien', 'ukrainisch', 'ucraino'),
    'hu': ('hungarian', 'hungaro', 'hongrois', 'ungarisch', 'ungherese'),
    'el': ('greek', 'griego', 'grec', 'griechisch', 'greco'),
    'th': ('thai', 'tailandes', 'thailandais', 'thailandisch', 'tailandese'),
}
# A two-letter code in brackets: "Language Pack (DE)".
_CODES = {'EN': 'en', 'ES': 'es', 'FR': 'fr', 'DE': 'de', 'IT': 'it', 'PT': 'pt', 'BR': 'pt',
          'NL': 'nl', 'RU': 'ru', 'JA': 'ja', 'JP': 'ja', 'KO': 'ko', 'KR': 'ko', 'ZH': 'zh',
          'CN': 'zh', 'TW': 'zh', 'PL': 'pl', 'AR': 'ar', 'TR': 'tr', 'CS': 'cs', 'CZ': 'cs',
          'SV': 'sv', 'DA': 'da', 'NO': 'no', 'FI': 'fi', 'UK': 'uk', 'UA': 'uk', 'HU': 'hu',
          'EL': 'el', 'GR': 'el', 'TH': 'th'}
_CODE = re.compile(r"\(([A-Z]{2})\)")

_PHRASES = sorted(((w, code) for code, words in _WORDS.items() for w in words),
                  key=lambda item: -len(item[0]))
_WORD_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w, _ in _PHRASES) + r")\b")
_WORD_CODE = dict(_PHRASES)


def _plain(text):
    """Lower case without accents, so "Español" and "Espanol" read the same."""
    decomposed = unicodedata.normalize('NFKD', text or '')
    return ''.join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def pack_language(name):
    """The language a DLC named `name` is a language pack of, or None when the name
    does not plainly say it is one, or names no language or more than one."""
    if not name:
        return None
    plain = _plain(name)
    if not _PACK.search(plain):
        return None
    found = {_WORD_CODE[m] for m in _WORD_RE.findall(plain)}
    found |= {_CODES[c] for c in _CODE.findall(name) if c in _CODES}
    return found.pop() if len(found) == 1 else None


def normalize(codes):
    """The setting's value kept to known codes, in the offered order, once each."""
    wanted = {str(c).strip().lower() for c in (codes or []) if c}
    return [code for code in LANGUAGES if code in wanted]


def hidden(name, chosen):
    """True when `name` is a language pack in a language not among `chosen`. Nothing is
    hidden while no language is chosen (the setting's default: every DLC counts)."""
    if not chosen:
        return False
    language = pack_language(name)
    return language is not None and language not in chosen


_cache = {'at': 0.0, 'chosen': ()}


def chosen_languages():
    """The languages chosen in Settings, read again at most every two seconds: SQL
    calls `sql_hidden` once per DLC row."""
    now = time.monotonic()
    if now - _cache['at'] > 2:
        try:
            from settings import get_settings
            codes = get_settings()['library']['management'].get('dlc_languages') or []
            _cache['chosen'] = tuple(normalize(codes))
        except Exception:
            _cache['chosen'] = ()
        _cache['at'] = now
    return _cache['chosen']


def forget_cache():
    """Read the setting afresh on the next call (after Settings saves it)."""
    _cache['at'] = 0.0


def sql_hidden(name):
    """`op_dlc_hidden(name)` in SQL: 1 for a language pack in a language not chosen."""
    try:
        return 1 if hidden(name, chosen_languages()) else 0
    except Exception:
        return 0
