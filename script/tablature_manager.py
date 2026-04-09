"""Command-line tool for storing guitar tablatures and exporting them as PDFs.

The tool keeps tablatures in a JSON library. Songs can be added from JSON
files, listed, and exported to printable PDF sheets that include the chord
progression and raw tablature lines for each section.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional

LIBRARY_TEMPLATE = {"songs": []}


def _ensure_list_of_strings(value: Iterable[str], field_name: str) -> List[str]:
    strings = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"Expected string entries in '{field_name}', got {type(item)!r}.")
        strings.append(item)
    return strings


@dataclass
class Section:
    name: str
    chords: List[str] = field(default_factory=list)
    tablature: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Section":
        if "name" not in data:
            raise ValueError("Section is missing the required 'name' field.")
        chords = _ensure_list_of_strings(data.get("chords", []), "chords")
        tablature = _ensure_list_of_strings(data.get("tablature", []), "tablature")
        return cls(name=data["name"], chords=chords, tablature=tablature)


@dataclass
class Song:
    title: str
    artist: Optional[str] = None
    sections: List[Section] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Song":
        if "title" not in data:
            raise ValueError("Song definition requires a 'title'.")
        sections_data = data.get("sections", [])
        if not isinstance(sections_data, list):
            raise ValueError("The 'sections' field must be a list of section definitions.")
        sections = [Section.from_dict(section) for section in sections_data]
        artist = data.get("artist")
        if artist is not None and not isinstance(artist, str):
            raise ValueError("The optional 'artist' field must be a string when provided.")
        return cls(title=data["title"], artist=artist, sections=sections)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "artist": self.artist,
            "sections": [
                {"name": section.name, "chords": section.chords, "tablature": section.tablature}
                for section in self.sections
            ],
        }


class TablatureLibrary:
    """Small helper class that stores song data as JSON on disk."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._data = self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return json.loads(json.dumps(LIBRARY_TEMPLATE))
        with self.path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if "songs" not in data or not isinstance(data["songs"], list):
            raise ValueError("Library file is malformed: it must contain a 'songs' list.")
        return data

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(self._data, handle, indent=2, ensure_ascii=False)

    @property
    def songs(self) -> List[dict]:
        return self._data["songs"]

    def add_song(self, song: Song) -> None:
        if any(existing.get("title") == song.title for existing in self.songs):
            raise ValueError(f"A song with the title '{song.title}' is already stored in the library.")
        self.songs.append(song.to_dict())
        self._save()

    def list_titles(self) -> List[str]:
        return [song.get("title", "<bez tytułu>") for song in self.songs]

    def get_song(self, title: str) -> Song:
        for song in self.songs:
            if song.get("title") == title:
                return Song.from_dict(song)
        raise ValueError(f"Song '{title}' was not found in the library.")


class PDFExporter:
    """Exports song data to a clean, printable PDF file."""

    def __init__(self, song: Song, output_path: Path) -> None:
        self.song = song
        self.output_path = output_path

    def export(self) -> None:
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.units import inch
            from reportlab.pdfgen import canvas
        except ImportError as exc:
            raise RuntimeError(
                "The 'reportlab' package is required for PDF export. Install it with 'pip install reportlab'."
            ) from exc

        page_width, page_height = letter
        margin = 0.75 * inch
        text_cursor = page_height - margin

        pdf = canvas.Canvas(str(self.output_path), pagesize=letter)
        pdf.setTitle(f"{self.song.title} - Tablatura")

        def move_cursor(lines: int = 1, spacing: float = 14) -> None:
            nonlocal text_cursor
            text_cursor -= lines * spacing
            if text_cursor <= margin:
                pdf.showPage()
                pdf.setFont("Helvetica", 12)
                text_cursor = page_height - margin

        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(margin, text_cursor, self.song.title)
        move_cursor(spacing=26)

        if self.song.artist:
            pdf.setFont("Helvetica", 14)
            pdf.drawString(margin, text_cursor, f"Artysta: {self.song.artist}")
            move_cursor(spacing=22)

        for section in self.song.sections:
            pdf.setFont("Helvetica-Bold", 14)
            pdf.drawString(margin, text_cursor, section.name)
            move_cursor()

            if section.chords:
                pdf.setFont("Helvetica", 12)
                pdf.drawString(margin, text_cursor, "Akordy: " + " | ".join(section.chords))
                move_cursor()

            if section.tablature:
                pdf.setFont("Courier", 11)
                for line in section.tablature:
                    pdf.drawString(margin, text_cursor, line)
                    move_cursor()

            move_cursor(spacing=14)

        pdf.save()


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Przechowuje tabulatury w pliku JSON i pozwala eksportować je do plików PDF. "
            "Tabulatury dodaje się na podstawie plików JSON opisujących utwory."
        )
    )
    parser.add_argument(
        "--library",
        type=Path,
        default=Path("tablature_library.json"),
        help="Ścieżka do pliku biblioteki. Jeśli nie istnieje zostanie utworzony automatycznie.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Dodaje nową tabulaturę z pliku JSON do biblioteki.")
    add_parser.add_argument(
        "song_file",
        type=Path,
        help="Ścieżka do pliku JSON z definicją utworu (tytuł, opcjonalnie artysta i sekcje).",
    )

    subparsers.add_parser("list", help="Wyświetla listę dostępnych utworów.")

    export_parser = subparsers.add_parser("export", help="Eksportuje wskazany utwór do pliku PDF.")
    export_parser.add_argument("title", help="Tytuł utworu do wyeksportowania.")
    export_parser.add_argument("output", type=Path, help="Ścieżka docelowego pliku PDF.")

    return parser.parse_args()


def _load_song_definition(path: Path) -> Song:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return Song.from_dict(data)


def command_add(library: TablatureLibrary, song_file: Path) -> None:
    song = _load_song_definition(song_file)
    library.add_song(song)
    print(f"Dodano utwór '{song.title}' do biblioteki '{library.path}'.")


def command_list(library: TablatureLibrary) -> None:
    titles = library.list_titles()
    if not titles:
        print("Biblioteka jest pusta. Dodaj tabulaturę poleceniem 'add'.")
        return
    print("Dostępne utwory:")
    for title in titles:
        print(f" - {title}")


def command_export(library: TablatureLibrary, title: str, output: Path) -> None:
    song = library.get_song(title)
    exporter = PDFExporter(song, output)
    exporter.export()
    print(f"Zapisano PDF z tabulaturą pod ścieżką '{output}'.")


def main() -> None:
    args = _parse_arguments()
    library = TablatureLibrary(args.library)

    if args.command == "add":
        command_add(library, args.song_file)
    elif args.command == "list":
        command_list(library)
    elif args.command == "export":
        command_export(library, args.title, args.output)
    else:
        raise ValueError(f"Nieznane polecenie: {args.command}")


if __name__ == "__main__":
    main()
