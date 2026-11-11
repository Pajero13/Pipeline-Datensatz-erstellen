# preprocess_dataset.py
#
# Bild-Pipeline für den Datensatz (Kompressionspass):
#
#   natives Bild → EXIF-Transpose
#   → Resize (Lanczos, kürzere Seite auf Groesse, proportional)
#   → CenterCrop (Groesse × Groesse, zentriert)
#   → JPEG q96 (subsampling=0, 4:4:4) in den Speicher
#   → abspeichern als PNG
#
# Das Resize+CenterCrop entspricht dem bisherigen ComfyUI-Workflow
# (workflow_bild_skalieren.json: resize_mode "longest_side" +
# output_mode "crop", crop_position "center") - der ganze Bildinhalt
# bleibt dabei möglichst erhalten, kein hartes Herausschneiden eines
# kleinen Ausschnitts aus hochauflösenden Quellen.
#
# Batch-Unterordner werden unterstützt (wie in den anderen Skripten
# via get_batches): Unterordner des Eingabeordners werden als Batches
# behandelt und die Ordnerstruktur in den Zielordner gespiegelt
# (e.g. input/b1/IMG_x.jpg -> input_preprocessed/b1/IMG_x.png).
#
# Wichtig:
#   - Es wird immer nur GENAU EIN q96-Pass pro Bild gemacht und beide
#     Klassen (real + KI) durchlaufen exakt denselben Pass. Die
#     Kompressionshistorie ist damit klassenunabhängig und kann kein
#     Shortcut-Signal sein (Gleichbehandlung, siehe Grommelt et al.
#     2024, "Fake or JPEG": JPEG ist nicht idempotent, GenImage-Bias
#     war 0x vs. 2x Kompression).
#   - Das PNG ist verlustfrei, die q96-Kompression wirkt also genau
#     1x auf das Pixel, das danach trainiert wird.
#   - Es wird NUR aus nativen Quellbildern abgeleitet (Source of
#     Truth), niemals aus bereits komprimierten Dateien.
#   - Outputs werden nicht überschrieben (fortsetzbar), ausser mit
#     --overwrite.
#
# Beispiele:
#   # 1. Pass: Reals vorverarbeiten (vor der Caption-Generierung)
#   python preprocess_dataset.py --input input --output input_preprocessed --size 384
#
#   # 2. Pass: generierte KI-Bilder (1024x1024) nachverarbeiten
#   python preprocess_dataset.py --input output/flux1 --output output_preprocessed/flux1 --size 384
#
#   # 512-Variante für die Auflösungs-Ablation (aus denselben nativen):
#   python preprocess_dataset.py --input input --output input_preprocessed_512 --size 512

import argparse
import io
import json
import time
from pathlib import Path

from PIL import Image, ImageOps

from comfy import format_dauer


BILD_MUSTER = ["*.jpg", "*.jpeg", "*.png", "*.JPG", "*.JPEG", "*.PNG"]

# Datei, in der alle übersprungenen (zu kleinen) Bild-IDs gesammelt
# werden - der Split-Bau muss diese Ausschlüsse berücksichtigen,
# damit sie nicht in train/val/test landen.
ZU_KLEIN_DATEINAME = "_zu_klein_uebersprungen.json"


class ZuKleinFehler(ValueError):
    """Bild ist kleiner als die Zielgröße (wird übersprungen, nicht komprimiert)."""


def parse_args():

    parser = argparse.ArgumentParser(
        description="Resize + CenterCrop + JPEG q96 (4:4:4) + PNG-Ablage aus nativen Bildern."
    )

    parser.add_argument(
        "--input",
        required=True,
        help="Ordner mit nativen Quellbildern (Source of Truth), inkl. Batch-Unterordner.",
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Zielordner für die abgeleiteten PNGs.",
    )

    parser.add_argument(
        "--size",
        type=int,
        required=True,
        help="Kantenlänge nach Resize+CenterCrop (Pflichtargument - Reals und KI-Bilder "
        "müssen beide mit derselben Größe abgeleitet werden).",
    )

    parser.add_argument(
        "--quality",
        type=int,
        default=96,
        help="JPEG-Qualität des Kompressionspasses (Standard: 96).",
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Existierende Zieldateien erneut erzeugen (Standard: überspringen).",
    )

    return parser.parse_args()


def center_crop(bild: Image.Image, groesse: int) -> Image.Image:

    breite, hoehe = bild.size

    links = (breite - groesse) // 2
    oben = (hoehe - groesse) // 2

    return bild.crop((links, oben, links + groesse, oben + groesse))


def resize_proportional(bild: Image.Image, groesse: int) -> Image.Image:

    breite, hoehe = bild.size

    skalierung = groesse / min(breite, hoehe)
    neue_groesse = (round(breite * skalierung), round(hoehe * skalierung))

    return bild.resize(neue_groesse, Image.Resampling.LANCZOS)


def bild_verarbeiten(
    quellen_datei: Path,
    ziel_datei: Path,
    groesse: int,
    qualitaet: int,
) -> None:

    with Image.open(quellen_datei) as bild:

        bild = ImageOps.exif_transpose(bild)

        if bild.mode != "RGB":
            bild = bild.convert("RGB")

        if min(bild.size) < groesse:
            raise ZuKleinFehler(
                f"Zu klein ({bild.size[0]}x{bild.size[1]}) "
                f"für Resize+CenterCrop({groesse}): {quellen_datei.name}"
            )

        # Erst proportional skalieren (ganzer Bildinhalt bleibt
        # erhalten), dann zentriert quadratisch zuschneiden.
        bild = resize_proportional(bild, groesse)
        bild = center_crop(bild, groesse)

        # JPEG-Pass wirkt nur auf die Pixel im Speicher - die Datei
        # selbst wird nie als JPEG abgelegt, sondern als PNG.
        puffer = io.BytesIO()
        bild.save(puffer, format="JPEG", quality=qualitaet, subsampling=0)
        puffer.seek(0)

        komprimiert = Image.open(puffer)
        komprimiert.load()

    ziel_datei.parent.mkdir(parents=True, exist_ok=True)
    komprimiert.save(ziel_datei, format="PNG")


if __name__ == "__main__":

    args = parse_args()

    print("== preprocess_dataset.py ==\n")

    start_zeit = time.perf_counter()

    quellen_ordner = Path(args.input)
    ziel_ordner = Path(args.output)

    # Batch-Unterordner mitlesen: rglob findet auch Dateien in
    # Unterordnern; die relative Ordnerstruktur wird in den
    # Zielordner gespiegelt.
    dateien = []
    for muster in BILD_MUSTER:
        dateien.extend(quellen_ordner.rglob(muster))
    dateien = sorted(
        set(dateien),
        key=lambda d: d.relative_to(quellen_ordner).as_posix().lower(),
    )

    if not dateien:
        raise SystemExit(f"Keine Bilder gefunden in: {quellen_ordner}")

    n = len(dateien)

    verarbeitet = 0
    uebersprungen = 0
    uebersprungen_zu_klein = 0
    fehlgeschlagen = 0

    for i, datei in enumerate(dateien):

        relation = datei.relative_to(quellen_ordner)
        ziel_datei = ziel_ordner / relation.parent / f"{datei.stem}.png"
        bezeichnung = relation.as_posix()

        if ziel_datei.exists() and not args.overwrite:
            print(f"Verarbeite: {bezeichnung} ({i + 1} von {n}) - übersprungen, existiert bereits")
            uebersprungen += 1
            continue

        print(f"Verarbeite: {bezeichnung} ({i + 1} von {n})")

        try:
            bild_verarbeiten(datei, ziel_datei, args.size, args.quality)
            verarbeitet += 1
        except ZuKleinFehler as fehler:

            uebersprungen_zu_klein += 1
            print(f"UEBERSPRUNGEN {fehler}")

            # ID (Stem) + Grösse in die Ausschlussliste aufnehmen
            # (zusammengeführt mit bestehenden Einträgen, damit
            # fortgesetzte Läufe die Liste nicht verlieren).
            zu_klein_datei = ziel_ordner / ZU_KLEIN_DATEINAME
            eintraege = {}
            if zu_klein_datei.exists():
                eintraege = json.loads(
                    zu_klein_datei.read_text(encoding="utf-8")
                )
            with Image.open(datei) as bild:
                eintraege[datei.stem] = f"{bild.size[0]}x{bild.size[1]}"
            ziel_datei.parent.mkdir(parents=True, exist_ok=True)
            zu_klein_datei.write_text(
                json.dumps(eintraege, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

        except Exception as fehler:
            fehlgeschlagen += 1
            print(f"FEHLER bei {bezeichnung}: {fehler}")

    end_zeit = time.perf_counter()

    print()
    print(f"Dauer: {format_dauer(end_zeit - start_zeit)}")

    print("\n== preprocess_dataset.py == abgeschlossen")
    print(f"Verarbeitet:    {verarbeitet}")
    print(f"Übersprungen:   {uebersprungen} (Zieldatei existierte bereits)")
    print(f"Zu klein:       {uebersprungen_zu_klein} (siehe {ZU_KLEIN_DATEINAME} im Zielordner)")
    print(f"Fehlgeschlagen: {fehlgeschlagen}")
    print(f"Zielordner:     {ziel_ordner}")
