# Bundled PDF font

`NotoSans-Regular.ttf` is the unmodified Noto Sans Regular font from
[notofonts/noto-fonts](https://github.com/notofonts/noto-fonts/blob/main/hinted/ttf/NotoSans/NotoSans-Regular.ttf).
The copyright notice and SIL Open Font License 1.1 are included in [OFL.txt](OFL.txt).

It is embedded in generated PDFs for portable English and Vietnamese text.
Input text is normalized to NFC. Characters outside this font's coverage are
printed as `[U+XXXX]` rather than silently rendered as missing glyphs; the
original text remains in JSON and SVG outputs.
