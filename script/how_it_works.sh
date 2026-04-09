#!/usr/bin/env bash
set -euo pipefail

LIBRARY_PATH="${1:-/tmp/tablature_demo_library.json}"
OUTPUT_PDF="${2:-/tmp/tablature_demo_output.pdf}"
SONG_JSON="script/examples/sample_song.json"
SONG_TITLE="Akordy Przykładowe"

printf '== Demo tabulatur manager ==\n'
printf 'Biblioteka: %s\n' "$LIBRARY_PATH"
printf 'PDF: %s\n\n' "$OUTPUT_PDF"

rm -f "$LIBRARY_PATH" "$OUTPUT_PDF"

printf '1) Dodajemy utwór do biblioteki...\n'
python script/tablature_manager.py --library "$LIBRARY_PATH" add "$SONG_JSON"

printf '\n2) Sprawdzamy listę utworów...\n'
python script/tablature_manager.py --library "$LIBRARY_PATH" list

printf '\n3) Próbujemy wyeksportować PDF...\n'
if python script/tablature_manager.py --library "$LIBRARY_PATH" export "$SONG_TITLE" "$OUTPUT_PDF"; then
  printf 'OK: PDF gotowy pod: %s\n' "$OUTPUT_PDF"
else
  printf 'UWAGA: Eksport PDF nieudany (najczęściej brak reportlab).\n'
  printf 'Zainstaluj: pip install reportlab\n'
  exit 1
fi
