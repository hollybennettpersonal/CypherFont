from foundrytools import Font
from bs4 import BeautifulSoup, NavigableString
import random
import json
from pathlib import Path
import os


random.seed(42)


import unicodedata

import unicodedata
import regex

EMOJI_SEQUENCE = regex.compile(
    r"\A(?:"
    r"\p{Extended_Pictographic}"
    r"(?:\uFE0F|\p{Emoji_Modifier}|\u200D\p{Extended_Pictographic})*"
    r"|\p{Regional_Indicator}{2}"
    r")\Z",
    regex.VERSION1
)

def is_emoji_sequence(text: str) -> bool:
    return bool(EMOJI_SEQUENCE.fullmatch(text))


def is_safe_replacement(codepoint):
    ch = chr(codepoint)
    category = unicodedata.category(ch)
    bidi = unicodedata.bidirectional(ch)

    # no whitespace or invisible/control characters.
    if ch.isspace():
        return False

    if category in {"Cc", "Cf", "Cs", "Cn", "Zl", "Zp", "Zs"}:
        return False

    # Never use combining marks as replacement characters.
    if category.startswith("M"):
        return False

    # Exclude right-to-left and Arabic-number directionality.
    if bidi in {"R", "AL", "AN"}:
        return False

    # Exclude conjoining Hangul jamo, which merge with their neighbors.
    if regex.fullmatch(r"[\p{HST=L}\p{HST=V}\p{HST=T}]", ch):
        return False

    # Exclude characters that Unicode normalization would replace.
    if unicodedata.normalize("NFC", ch) != ch:
        return False

    return True

def is_whitespace_or_invisible(ch):
    if isinstance(ch, int):
        ch = chr(ch)

    category = unicodedata.category(ch)

    return (
        ch.isspace()
        or category in {"Cc", "Cf", "Zl", "Zp", "Zs"}
        or category.startswith("M")
    )
def is_special_character(ch: str) -> bool:
    """
    Return True for whitespace, combining marks, format controls,
    and unusual characters outside the intended scripts.

    Preserves ordinary letters, digits, punctuation, symbols,
    and individual emoji code points.
    """
    if is_whitespace_or_invisible(ch):
        return True
    if type(ch) is int:
        ch = chr(ch)
    if len(ch) != 1:
        raise ValueError("Expected exactly one Unicode code point")

    category = unicodedata.category(ch)

    # Reject whitespace.
    if ch.isspace():
        return True

    # Preserve individual emoji characters and emoji components.
    if regex.fullmatch(
        r"[\p{Extended_Pictographic}\p{Emoji_Presentation}"
        r"\p{Emoji_Modifier}\p{Regional_Indicator}\uFE0E\uFE0F\u200D]",
        ch
    ):
        return False

    # Reject controls, formatting characters, separators,
    # unassigned code points, and surrogates.
    if category in {"Cc", "Cf", "Cs", "Cn", "Zl", "Zp", "Zs"}:
        return True

    # Reject combining marks.
    if category.startswith("M"):
        return True

    # Permit letters from the supported scripts.
    if category.startswith("L") and get_language(ch) is not None:
        return False

    # Permit decimal digits, punctuation, and symbols.
    if category.startswith(("N", "P", "S")):
        return False

    return True

# Kanji and Mandarin share the Han script: Unicode gives both the same
# code points, so a single character cannot tell them apart.
SUPPORTED_SCRIPTS = (
    "Latin",
    "Cyrillic",
    "Hiragana",
    "Katakana",
    "Han",
    "Hangul",
    "Arabic",
)

SCRIPT_PATTERNS = {
    script: regex.compile(rf"\p{{Script={script}}}")
    for script in SUPPORTED_SCRIPTS
}

def get_language(ch):
    """
    Return the name of the supported script ch belongs to, or None.

    Digits, punctuation, and other characters shared between scripts
    return None.
    """
    for script, pattern in SCRIPT_PATTERNS.items():
        if pattern.fullmatch(ch):
            return script
    return None


def get_character_mapping(font):
    # Format 14 subtables only list variation sequences. Their cmap is
    # always empty, so including one would leave no common code points.
    unicode_subtables = [
        subtable
        for subtable in font.t_cmap.table.tables
        if subtable.isUnicode() and subtable.format != 14
    ]

    if not unicode_subtables:
        raise ValueError("Font has no Unicode cmap subtables")

    # Use code points present in every Unicode subtable.
    # This avoids introducing mappings into subtables that did not
    # originally contain the corresponding code points.
    common_codepoints = set(unicode_subtables[0].cmap)

    for subtable in unicode_subtables[1:]:
        common_codepoints.intersection_update(subtable.cmap)

    # Only shuffle code points whose glyph mappings agree across
    # all Unicode subtables.
    cmap = {}

    for cp in common_codepoints:
        glyphs = {
            subtable.cmap[cp]
            for subtable in unicode_subtables
        }

        if len(glyphs) == 1:
            cmap[cp] = glyphs.pop()

    # Begin with the original mapping.
    font_mapping = dict(cmap)
    charmap = {
        chr(cp): chr(cp)
        for cp in cmap
    }

    # Group characters by script and Unicode general category, so letters
    # only swap within their own script, and uppercase and lowercase
    # letters stay separate.
    groups = {}

    for cp in cmap:
        ch = chr(cp)
        category = unicodedata.category(ch)
        language = get_language(ch)

        if (
            category.startswith("L") # letter
            and language is not None
            and not is_special_character(ch)
            and is_safe_replacement(cp)
        ):
            groups.setdefault((language, category), []).append(cp)

    eligible_count = 0

    for codepoints in groups.values():
        # A group needs at least two characters to be shuffled.
        if len(codepoints) < 2:
            continue
        shuffled = codepoints.copy()
        random.shuffle(shuffled)
        for destination_cp, source_cp in zip(codepoints, shuffled):
            # The replacement code point renders the original glyph.
            font_mapping[destination_cp] = cmap[source_cp]

            # Original source text is encoded using the destination
            # code point that now renders its original glyph.
            charmap[chr(source_cp)] = chr(destination_cp)

        eligible_count += len(codepoints)

    print(f"Eligible code points: {eligible_count}")
    print(
        "Scrambled mappings:",
        sum(font_mapping[cp] != cmap[cp] for cp in cmap)
    )
    return font_mapping, charmap

def scramble_characters(original_font_location, font_output_location, charmap_output_location):
    """Scrambles the given font glyphs. Only scrambles within languages, and only letters to avoid weird formatting issues in browsers. """
    font = Font(original_font_location)
    encoder, charmap = get_character_mapping(font)

    # Modify only existing mappings in the Unicode subtables.
    # Do not modify glyph outlines, metrics, or OpenType layout tables.
    for subtable in font.t_cmap.table.tables:
        if not subtable.isUnicode():
            continue
        for codepoint, glyph in encoder.items():
            if codepoint in subtable.cmap:
                subtable.cmap[codepoint] = glyph
    # Save the font with its original glyph data and layout tables.
    font.save(font_output_location)
    # Save the text transformation.
    with open(charmap_output_location, "w", encoding="utf-8") as f:
        json.dump(charmap, f, ensure_ascii=False, indent=2)
    print(f"Scrambled font saved to: {font_output_location}")
    print(f"Character map saved to: {charmap_output_location}")

def replace_text(charmap, text):
    return "".join(
            charmap.get(char, char)
            for char in text
        )

def replace_html_text(html_text, charmap):
    soup = BeautifulSoup(html_text, "html.parser")

    for text_node in list(soup.find_all(string=True)):
        # Skip text inside links, including links nested in paragraphs.
        # if text_node.find_parent("a") is not None:
        #     continue

        # Avoid modifying JavaScript or CSS.
        if text_node.find_parent(["script", "style"]) is not None:
            continue

        original = str(text_node)
        transformed = replace_text(charmap, original)

        if transformed != original:
            text_node.replace_with(NavigableString(transformed))

    return str(soup)

def replace_html_files(html_files, charmap, destination_folder):
    if type(html_files) is str:
        html_files = [html_files]
    for filename in html_files:
        with open(filename, "r", encoding="utf-8") as f:
            filedata = f.read()
        new_text = replace_html_text(filedata, charmap)
        newfilename = os.path.join(destination_folder, Path(filename).name)
        with open(newfilename, "w") as f:
            f.write(new_text)

def test_all_renderings():
    texts = [("examples/arial-font/arial.ttf", "output/latin_scrambled.ttf", "output/latin_scrambled.json","Latin"),
            ("examples/cyrillic/cocogoose.compressed-trial-regular.ttf", "output/cyrillic_scrambled.ttf", "output/cyrillic_scrambled.json", "Cyrillic"),
             ("examples/mandarin_simplified/YRDZST Semibold.ttf", "output/han-scrambled.ttf","output/han-scrambled.json","Mandarin"),
             ("examples/hangul/NanumGothic-Regular.ttf", "output/hangul-scrambled.ttf","output/hangul-scrambled.json", "Hangul"), 
             ("examples/japanese/NotoSansJP-VariableFont_wght.ttf", "output/japanese-scrambled.ttf","output/japanese-scrambled.json", "Japanese"),]
    for text in texts:
        original_font, scrambled_font, charmap_location, text_name = text
        scramble_characters(original_font, scrambled_font, charmap_location)
        with open(charmap_location, "r") as f: charmap = json.load(f)
        test_rendering(scrambled_font,charmap, text_name)


def test_rendering(fontfile, charmap, text_name="Latin"):
    """Shows a rendering of a test text for the given script, and underneath the unreplaced script in the text (so you can make sure
    the code actually replaced the characters"""
    # test_texts = ["Arabic","Cyrillic","Hangul","Latin","Mandarin", "Japanese"]
    text_name = text_name.capitalize()
    if "japan" not in text_name.lower():
        text_name = str(Path("test_texts").joinpath(Path(text_name).with_suffix(".txt")))
        with open(text_name, "r") as f:
            text = f.read()
        from PIL import ImageFont, ImageDraw, Image
        image = Image.new("RGB",(1000,500),(0,0,0))
        draw = ImageDraw.Draw(image)
        # use a bitmap font
        font = ImageFont.truetype(fontfile,18)
        draw.text((10, 10), replace_text(charmap, text), font=font)
        draw.text((10,30), text, font=font)
        image.show()
    else:
        text_names = ["Hiragana","Kanji","Katakana"]
        text_names = [str(Path("test_texts").joinpath(Path(text_name).with_suffix(".txt"))) for text_name in text_names]
        texts = []
        for text_name in text_names:
            with open(text_name, "r") as f:
                texts.append(f.read())
        
        from PIL import ImageFont, ImageDraw, Image
        image = Image.new("RGB",(1000,500),(0,0,0))
        draw = ImageDraw.Draw(image)
        # use a bitmap font
        font = ImageFont.truetype(fontfile,18)
        draw.text((10, 10), replace_text(charmap, texts[0]), font=font)
        draw.text((10, 30), texts[0], font=font)
        draw.text((10,50), replace_text(charmap, texts[1]), font=font)
        draw.text((10, 70), texts[1], font=font)
        draw.text((10,90), replace_text(charmap, texts[2]), font=font)
        draw.text((10, 110), texts[2], font=font)
        image.show()


if __name__ == "__main__":
    test_all_renderings()
