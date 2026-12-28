# CypherFont
A font scrambler- switches around the mapping of glyphs and unicode characters, so people can read your website but scrapers and LLMs can't. Also prevents visually impaired people from using screen readers- make sure to include a sound file containing the text of your website to maintain access. Lightweight framework compatible with flask and static webhosting. Currently only supports .ttf format.

Use scramble_characters in scramble_font.py to do the scrambling. Then, use the generated charmap .json file to replace your characters back to the original glyph. Example fonts not included due to liscensing.

Example:
```python
# Generating the scrambled font
scramble_characters("arial.ttf", "arial-scrambled.ttf", "charmap.json")
# Scramble the characters in your .html file
replace_html_files("home.html", "charmap.json", "output_html/")
```
Written for python 3.13, should work for python=<3.11

Currently supported scripts:
Cyrillic
Latin
Mandarin (simp.)
Hiranga, Katakana, Kanji
Hangul

Scripts on the to-do list:
Arabic
Devanagari
Persian
Urdu

