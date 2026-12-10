# Bundled caption fonts

## NotoSansTelugu-Bold.ttf

- Source: `googlefonts/noto-fonts` (hinted TTF)
- License: SIL Open Font License 1.1; see `OFL.txt`
- Used by: ASS caption/banner styles for Telugu-script clips
- Family name embedded in the font: `Noto Sans Telugu` (Bold)

The engine copies these font files into each render's `fonts/` directory and
passes it to FFmpeg/libass through `subtitles=...:fontsdir=fonts`.

For Latin scripts, the engine uses `SUBTITLE_FONT` (Arial Black locally,
DejaVu Sans in the Docker image). A Nirmala UI installation can be selected on
Windows by setting `SUBTITLE_TELUGU_FONT=Nirmala UI`, but the bundled Noto font
keeps rendering consistent on Linux deployments.
