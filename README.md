# CypherFont
A font scrambler- switches around the mapping of glyphs and unicode characters, so people can read your website but scrapers and LLMs can't. Also prevents visually impaired people from reading- make sure to include a sound file containing the text of your website to maintain access. Lightweight framework compatible with flask and static webhosting. Currently only supports latin characters on .ttf file format. 

# TODO
Cyrillic, Hiragana, Katakana, Kanji, Mandarin, Hangul, Arabic support incoming

Better scrambling algorithm- Current algorithm is a one-to-one cypher, and pretty trivial to decrypt the unicode

Automatic sound file generation

Github page for file upload

.odf support

.woff

.woff2
