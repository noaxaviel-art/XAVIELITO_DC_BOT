import re
import unicodedata

SMALL_CAPS = {
    'A': '\u1d00', 'B': '\u0299', 'C': '\u1d04', 'D': '\u1d05',
    'E': '\u1d07', 'F': '\ua730', 'G': '\u0262', 'H': '\u029c',
    'I': '\u026a', 'J': '\u1d0a', 'K': '\u1d0b', 'L': '\u029f',
    'M': '\u1d0d', 'N': '\u0274', 'O': '\u1d0f', 'P': '\u1d18',
    'Q': 'q',      'R': '\u0280', 'S': '\ua731', 'T': '\u1d1b',
    'U': '\u1d1c', 'V': '\u1d20', 'W': '\u1d21', 'X': 'x',
    'Y': '\u028f', 'Z': '\u1d22',
    'a': '\u1d00', 'b': '\u0299', 'c': '\u1d04', 'd': '\u1d05',
    'e': '\u1d07', 'f': '\ua730', 'g': '\u0262', 'h': '\u029c',
    'i': '\u026a', 'j': '\u1d0a', 'k': '\u1d0b', 'l': '\u029f',
    'm': '\u1d0d', 'n': '\u0274', 'o': '\u1d0f', 'p': '\u1d18',
    'q': 'q',      'r': '\u0280', 's': '\ua731', 't': '\u1d1b',
    'u': '\u1d1c', 'v': '\u1d20', 'w': '\u1d21', 'x': 'x',
    'y': '\u028f', 'z': '\u1d22',
}

MATH_BOLD = {}
MATH_ITALIC = {}
MATH_BOLD_ITALIC = {}
MATH_SANS = {}
MATH_SANS_BOLD = {}
MATH_SANS_ITALIC = {}
MATH_SANS_BOLD_ITALIC = {}
MATH_MONO = {}
DOUBLE_STRUCK = {}
FRAKTUR = {}
SCRIPT = {}
FULLWIDTH = {}

UPPER_START = 0x41
LOWER_START = 0x61

# Bold: U+1D400-U+1D433
for i in range(26):
    MATH_BOLD[chr(UPPER_START + i)] = chr(0x1D400 + i)
    MATH_BOLD[chr(LOWER_START + i)] = chr(0x1D41A + i)

# Italic: U+1D434-U+1D467
for i in range(26):
    MATH_ITALIC[chr(UPPER_START + i)] = chr(0x1D434 + i)
    MATH_ITALIC[chr(LOWER_START + i)] = chr(0x1D44E + i)

# Bold Italic: U+1D468-U+1D49B
for i in range(26):
    MATH_BOLD_ITALIC[chr(UPPER_START + i)] = chr(0x1D468 + i)
    MATH_BOLD_ITALIC[chr(LOWER_START + i)] = chr(0x1D482 + i)

# Sans: U+1D5A0-U+1D5D3
for i in range(26):
    MATH_SANS[chr(UPPER_START + i)] = chr(0x1D5A0 + i)
    MATH_SANS[chr(LOWER_START + i)] = chr(0x1D5BA + i)

# Sans Bold: U+1D5D4-U+1D607
for i in range(26):
    MATH_SANS_BOLD[chr(UPPER_START + i)] = chr(0x1D5D4 + i)
    MATH_SANS_BOLD[chr(LOWER_START + i)] = chr(0x1D5EE + i)

# Sans Italic: U+1D608-U+1D63B
for i in range(26):
    MATH_SANS_ITALIC[chr(UPPER_START + i)] = chr(0x1D608 + i)
    MATH_SANS_ITALIC[chr(LOWER_START + i)] = chr(0x1D622 + i)

# Sans Bold Italic: U+1D63C-U+1D66F
for i in range(26):
    MATH_SANS_BOLD_ITALIC[chr(UPPER_START + i)] = chr(0x1D63C + i)
    MATH_SANS_BOLD_ITALIC[chr(LOWER_START + i)] = chr(0x1D656 + i)

# Monospace: U+1D670-U+1D69F (no lowercase in this range, only uppercase + some extras)
# Actually mono has: U+1D670-U+1D69F for uppercase and U+1D69F doesn't exist...
# Let me check: Mono uppercase A-Z: U+1D670-U+1D689, lowercase a-z: U+1D68A-U+1D69F... no that's wrong
# Actually: Mono: U+1D670-U+1D69F = uppercase, and there is no dedicated lowercase mono block
# U+1D670-U+1D689 = A-Z, U+1D68A = 26 chars for... wait.
# Let me be precise. Monospace math alphanumeric:
# Capital A-Z: U+1D670 to U+1D689 (26 chars)
# But lowercase mono is at: no, there is no lowercase mono in the math alphanumeric block.
# Actually: U+1D68A to U+1D69F? That's only 22 chars. Hmm.
# Let me just use the actual characters:
MATH_MONO_MAP = {
    'A': '\U0001d670', 'B': '\U0001d671', 'C': '\U0001d672', 'D': '\U0001d673',
    'E': '\U0001d674', 'F': '\U0001d675', 'G': '\U0001d676', 'H': '\U0001d677',
    'I': '\U0001d678', 'J': '\U0001d679', 'K': '\U0001d67a', 'L': '\U0001d67b',
    'M': '\U0001d67c', 'N': '\U0001d67d', 'O': '\U0001d67e', 'P': '\U0001d67f',
    'Q': '\U0001d680', 'R': '\U0001d681', 'S': '\U0001d682', 'T': '\U0001d683',
    'U': '\U0001d684', 'V': '\U0001d685', 'W': '\U0001d686', 'X': '\U0001d687',
    'Y': '\U0001d688', 'Z': '\U0001d689',
    'a': '\U0001d68a', 'b': '\U0001d68b', 'c': '\U0001d68c', 'd': '\U0001d68d',
    'e': '\U0001d68e', 'f': '\U0001d68f', 'g': '\U0001d690', 'h': '\U0001d691',
    'i': '\U0001d692', 'j': '\U0001d693', 'k': '\U0001d694', 'l': '\U0001d695',
    'm': '\U0001d696', 'n': '\U0001d697', 'o': '\U0001d698', 'p': '\U0001d699',
    'q': '\U0001d69a', 'r': '\U0001d69b', 's': '\U0001d69c', 't': '\U0001d69d',
    'u': '\U0001d69e', 'v': '\U0001d69f', 'w': '\U0001d6a0', 'x': '\U0001d6a1',
    'y': '\U0001d6a2', 'z': '\U0001d6a3',
}
MATH_MONO.update(MATH_MONO_MAP)

# Double-struck: U+1D538-U+1D56B (but not all letters exist in double-struck)
DOUBLE_STRUCK_MAP = {
    'A': '\U0001d538', 'B': '\U0001d539', 'C': '\u2102', 'D': '\U0001d53b',
    'E': '\U0001d53c', 'F': '\U0001d53d', 'G': '\U0001d53e', 'H': '\u210d',
    'I': '\U0001d540', 'J': '\U0001d541', 'K': '\U0001d542', 'L': '\U0001d543',
    'M': '\U0001d544', 'N': '\u2115', 'O': '\U0001d546', 'P': '\u2119',
    'Q': '\u211a', 'R': '\u211d', 'S': '\U0001d54a', 'T': '\U0001d54b',
    'U': '\U0001d54c', 'V': '\U0001d54d', 'W': '\U0001d54e', 'X': '\U0001d54f',
    'Y': '\U0001d550', 'Z': '\u2124',
    'a': '\U0001d552', 'b': '\U0001d553', 'c': '\U0001d554', 'd': '\U0001d555',
    'e': '\U0001d556', 'f': '\U0001d557', 'g': '\U0001d558', 'h': '\U0001d559',
    'i': '\U0001d55a', 'j': '\U0001d55b', 'k': '\U0001d55c', 'l': '\U0001d55d',
    'm': '\U0001d55e', 'n': '\U0001d55f', 'o': '\U0001d560', 'p': '\U0001d561',
    'q': '\U0001d562', 'r': '\U0001d563', 's': '\U0001d564', 't': '\U0001d565',
    'u': '\U0001d566', 'v': '\U0001d567', 'w': '\U0001d568', 'x': '\U0001d569',
    'y': '\U0001d56a', 'z': '\U0001d56b',
}
DOUBLE_STRUCK.update(DOUBLE_STRUCK_MAP)

# Fraktur: U+1D504-U+1D537
FRAKTUR_MAP = {
    'A': '\U0001d504', 'B': '\U0001d505', 'C': '\u212d', 'D': '\U0001d507',
    'E': '\U0001d508', 'F': '\U0001d509', 'G': '\U0001d50a', 'H': '\u210c',
    'I': '\u2111', 'J': '\U0001d50d', 'K': '\U0001d50e', 'L': '\U0001d50f',
    'M': '\U0001d510', 'N': '\U0001d511', 'O': '\U0001d512', 'P': '\U0001d513',
    'Q': '\U0001d514', 'R': '\u211c', 'S': '\U0001d516', 'T': '\U0001d517',
    'U': '\U0001d518', 'V': '\U0001d519', 'W': '\U0001d51a', 'X': '\U0001d51b',
    'Y': '\U0001d51c', 'Z': '\u2128',
    'a': '\U0001d51e', 'b': '\U0001d51f', 'c': '\U0001d520', 'd': '\U0001d521',
    'e': '\U0001d522', 'f': '\U0001d523', 'g': '\U0001d524', 'h': '\U0001d525',
    'i': '\U0001d526', 'j': '\U0001d527', 'k': '\U0001d528', 'l': '\U0001d529',
    'm': '\U0001d52a', 'n': '\U0001d52b', 'o': '\U0001d52c', 'p': '\U0001d52d',
    'q': '\U0001d52e', 'r': '\U0001d52f', 's': '\U0001d530', 't': '\U0001d531',
    'u': '\U0001d532', 'v': '\U0001d533', 'w': '\U0001d534', 'x': '\U0001d535',
    'y': '\U0001d536', 'z': '\U0001d537',
}
FRAKTUR.update(FRAKTUR_MAP)

# Script: U+1D49C-U+1D4CF (some chars are missing from script)
SCRIPT_MAP = {
    'A': '\U0001d49c', 'B': '\u212c', 'C': '\U0001d49e', 'D': '\U0001d49f',
    'E': '\u2130', 'F': '\u2131', 'G': '\U0001d4a2', 'H': '\u210b',
    'I': '\u2110', 'J': '\U0001d4a5', 'K': '\U0001d4a6', 'L': '\u2112',
    'M': '\u2133', 'N': '\U0001d4a9', 'O': '\U0001d4aa', 'P': '\U0001d4ab',
    'Q': '\U0001d4ac', 'R': '\u211b', 'S': '\U0001d4ae', 'T': '\U0001d4af',
    'U': '\U0001d4b0', 'V': '\U0001d4b1', 'W': '\U0001d4b2', 'X': '\U0001d4b3',
    'Y': '\U0001d4b4', 'Z': '\U0001d4b5',
    'a': '\U0001d4b6', 'b': '\U0001d4b7', 'c': '\U0001d4b8', 'd': '\U0001d4b9',
    'e': '\u212f', 'f': '\U0001d4bb', 'g': '\u210a', 'h': '\U0001d4bd',
    'i': '\U0001d4be', 'j': '\U0001d4bf', 'k': '\U0001d4c0', 'l': '\U0001d4c1',
    'm': '\U0001d4c2', 'n': '\U0001d4c3', 'o': '\u2134', 'p': '\U0001d4c5',
    'q': '\U0001d4c6', 'r': '\U0001d4c7', 's': '\U0001d4c8', 't': '\U0001d4c9',
    'u': '\U0001d4ca', 'v': '\U0001d4cb', 'w': '\U0001d4cc', 'x': '\U0001d4cd',
    'y': '\U0001d4ce', 'z': '\U0001d4cf',
}
SCRIPT.update(SCRIPT_MAP)

# Fullwidth: U+FF21-U+FF3A (A-Z), U+FF41-U+FF5A (a-z), U+FF10-U+FF19 (0-9)
FULLWIDTH_MAP = {}
for i in range(26):
    FULLWIDTH_MAP[chr(UPPER_START + i)] = chr(0xFF21 + i)
    FULLWIDTH_MAP[chr(LOWER_START + i)] = chr(0xFF41 + i)


# Collection of all fancy-to-regular maps
FANCY_TO_REGULAR = {}
REGULAR_TO_FANCY = {}

ALL_STYLES = {}

def _build_style(name, mapping):
    ALL_STYLES[name] = mapping
    for regular, fancy in mapping.items():
        REGULAR_TO_FANCY.setdefault(regular, {})[name] = fancy
        FANCY_TO_REGULAR[fancy] = regular

_build_style('smallcaps', SMALL_CAPS)
_build_style('bold', MATH_BOLD)
_build_style('italic', MATH_ITALIC)
_build_style('bold_italic', MATH_BOLD_ITALIC)
_build_style('sans', MATH_SANS)
_build_style('sans_bold', MATH_SANS_BOLD)
_build_style('sans_italic', MATH_SANS_ITALIC)
_build_style('sans_bold_italic', MATH_SANS_BOLD_ITALIC)
_build_style('mono', MATH_MONO)
_build_style('doublestruck', DOUBLE_STRUCK)
_build_style('fraktur', FRAKTUR)
_build_style('script', SCRIPT)
_build_style('fullwidth', FULLWIDTH)

# Reverse mappings for old small-caps numbers that may exist in channel names
_OLD_NUM_MAP = {
    '\u1d6f': '0', '\u1d70': '1', '\u1d71': '2', '\u1d72': '3',
    '\u1d73': '4', '\u1d74': '5', '\u1d75': '6', '\u1d76': '7',
    '\u1d77': '8', '\u1d78': '9',
}
FANCY_TO_REGULAR.update(_OLD_NUM_MAP)


STYLE_META = [
    ('smallcaps',      'ᴀʏᴜᴅᴀ (Small Caps)'),
    ('bold',           '𝐀𝐲𝐮𝐝𝐚 (Bold)'),
    ('italic',         '𝐴𝑦𝑢𝑑𝑎 (Italic)'),
    ('bold_italic',    '𝑨𝒚𝒖𝒅𝒂 (Bold Italic)'),
    ('sans',           '𝖠𝗒𝗎𝖽𝖺 (Sans)'),
    ('sans_bold',      '𝗔𝘆𝘂𝗱𝗮 (Sans Bold)'),
    ('sans_italic',    '𝘈𝘺𝘶𝘥𝘢 (Sans Italic)'),
    ('sans_bold_italic','𝘼𝙮𝙪𝙙𝙖 (Sans Bold Italic)'),
    ('mono',           '𝙰𝚢𝚞𝚍𝚊 (Monospace)'),
    ('doublestruck',   '𝔸𝕪𝕦𝕕𝕒 (Double Struck)'),
    ('fraktur',        '𝔄𝔶𝔲𝔡𝔞 (Fraktur)'),
    ('script',         '𝒜𝓎𝓊𝒹𝒶 (Script)'),
    ('fullwidth',      'Ａｙｕｄａ (Fullwidth)'),
]


def to_regular(text):
    result = []
    for ch in text:
        result.append(FANCY_TO_REGULAR.get(ch, ch))
    return ''.join(result)


def convert_to_style(text, style):
    if style not in ALL_STYLES:
        return text
    mapping = ALL_STYLES[style]
    result = []
    for ch in text:
        result.append(mapping.get(ch, ch))
    return ''.join(result)


CLEAN_BLOCKLIST = set(
    '\u30fc' '\u2501' '\u2500' '\u2014' '\u2013'
    '\u002d' '\uff0d' '\uff1d' '\u2550' '\u2796'
    '\u3030' '\uff5e' '\u007e' '\u00b7' '\u2022'
    '_' '\ufe31' '\u2502' '\u2758' '\uff5c' '\u007c'
    '\u3018' '\u3019'  # 〘〙
    '\ufe30'           # ︰ vertical two dot leader
)


def clean_channel_name(name):
    name = to_regular(name)
    cleaned = []
    for ch in name:
        if ch in CLEAN_BLOCKLIST:
            continue
        cat = unicodedata.category(ch)
        if cat.startswith('L') or cat.startswith('N') or ch == ' ':
            cleaned.append(ch)
        elif _is_emoji(ch):
            cleaned.append(ch)
    result = ''.join(cleaned)
    result = re.sub(r' {2,}', ' ', result).strip()
    return result


_EMOJI_PATTERN = re.compile(
    '[\U0001F300-\U0001F9FF'  # Misc symbols, pictographs, emoticons, etc.
    '\U0001FA00-\U0001FA6F'  # Chess symbols
    '\U0001FA70-\U0001FAFF'  # Symbols and Pictographs Extended-A
    '\u2600-\u26FF'          # Misc symbols
    '\u2700-\u27BF'          # Dingbats
    '\u2300-\u23FF'          # Misc technical
    '\u2B50'                 # Star
    '\u2934\u2935'           # Arrows
    '\u25AA\u25AB\u25B6\u25C0\u25FB-\u25FE'  # Geometric shapes
    '\uFE0F'                 # Variation selector-16
    '\u200D'                 # ZWJ
    ']', flags=re.UNICODE
)


def _is_emoji(ch):
    return bool(_EMOJI_PATTERN.match(ch))


BRACKETS = set(
    '\u3018\u3019'  # 〘〙
    '\u3010\u3011'  # 【】
    '\u3016\u3017'  # 〖〗
    '\u300c\u300d'  # 「」
    '\u300e\u300f'  # 『』
    '\u005b\u005d'  # []
    '\u0028\u0029'  # ()
    '\u007b\u007d'  # {}
    '\uff3b\uff3d'  # ［］
    '\uff08\uff09'  # （）
    '\uff5b\uff5d'  # ｛｝
)


def has_emoji(text):
    return bool(_EMOJI_PATTERN.search(text))


def has_brackets(text):
    return any(ch in BRACKETS for ch in text)


def needs_prefix(text):
    return not has_emoji(text) and not has_brackets(text)


PREFIX = '\U0001f510\ufe31'  # 🔐︱
VERTICAL_BAR = '\ufe31'  # ︱


def split_emoji_prefix(text):
    parts = []
    remaining = text
    while remaining and _is_emoji(remaining[0]):
        parts.append(remaining[0])
        remaining = remaining[1:]
    if remaining and remaining[0] == VERTICAL_BAR:
        parts.append(remaining[0])
        remaining = remaining[1:]
    if remaining and remaining[0] == ' ':
        parts.append(remaining[0])
        remaining = remaining[1:]
    return ''.join(parts), remaining


def ensure_bar(text):
    prefix, body = split_emoji_prefix(text)
    if prefix and VERTICAL_BAR in prefix:
        return text
    if prefix:
        return prefix + VERTICAL_BAR + body
    return None


def add_prefix(text):
    bar = ensure_bar(text)
    if bar is not None:
        return bar
    return PREFIX + text


def style_with_prefix(text, style):
    prefix, body = split_emoji_prefix(text)
    styled = convert_to_style(body, style)
    return prefix + styled


def clean_style_with_prefix(text, style):
    prefix, body = split_emoji_prefix(text)
    regular = to_regular(body)
    cleaned = clean_channel_name(regular)
    styled = convert_to_style(cleaned, style)
    return prefix + styled


# Keep original functions for backwards compatibility
def to_small_caps(text):
    regular = to_regular(text)
    return clean_name(convert_to_style(regular, 'smallcaps'))


SEPARATORS = set(
    '\u30fc' '\u2501' '\u2500' '\u2014' '\u2013'
    '\u002d' '\uff0d' '\uff1d' '\u2550' '\u2796'
    '\u3030' '\uff5e' '\u007e' '\u00b7' '\u2022'
    '_' '\ufe31'  # ︱ vertical bar
    '\u2502'      # │ box drawing
    '\u2758'      # ❘ light vertical bar
    '\uff5c'      # ｼ fullwidth vertical line
    '\u007c'      # | vertical line
)

SEPARATOR_PATTERN = re.compile(
    r'[' + re.escape(''.join(SEPARATORS)) + r']{2,}'
)

TRAILING_SEPARATORS = re.compile(
    r'^[' + re.escape(''.join(SEPARATORS)) + r'\s]+|[' + re.escape(''.join(SEPARATORS)) + r'\s]+$'
)


def clean_name(name):
    name = SEPARATOR_PATTERN.sub(' ', name)
    name = TRAILING_SEPARATORS.sub('', name)
    name = re.sub(r' {2,}', ' ', name)
    return name.strip()
