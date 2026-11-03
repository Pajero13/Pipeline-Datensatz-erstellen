# pipeline_alle_workflows_flux1.py
#
# Führt die Pipeline-Schritte der Daten-Pipeline mit dem flux1-Modell
# (dev) automatisch nacheinander aus:
#
#   1. preprocess_dataset.py  (Reals vorverarbeiten: Resize +
#                             CenterCrop + JPEG q96 4:4:4 + PNG)
#   2. workflow_prompt_generieren.py  (Caption via Qwen3-VL)
#   3. workflow_bild_generieren_flux1.py  (Diffusion, 1024x1024)
#   4. preprocess_dataset.py  (KI-Bilder nachverarbeiten: derselbe
#                             Pass auf die generierten 1024er-Bilder)
#
# Die Zielgröße (--size) muss mitgegeben werden und gilt für beide
# Preprocessing-Pässe, damit reale und KI-Bilder dieselbe Auflösung
# bekommen. Ohne --size bricht das Skript mit Fehlermeldung ab.
#
# Vor jedem Schritt werden die relevanten Einstellungen sowie die
# gefundenen Batches (Unterordner) erfasst, dazu die Dauer jedes
# Schritts (und beim dritten Schritt zusätzlich die Dauer bis zum
# ersten Bild) - am Ende der Pipeline gesammelt als JSON-Protokoll
# gespeichert (siehe comfy.AUSGABE_DIR).
#
# Name der Protokoll-Datei:
#   - ohne Angabe: Zeitstempel
#   - mit "--name <bezeichnung>": <bezeichnung>.json
#
# Beispiel: python pipeline_alle_workflows_flux1.py --size 384 --name testlauf_1
#
# WICHTIG: Die einzelnen Schritte werden als separate Prozesse
# gestartet (subprocess), genau so, wie du sie bisher einzeln mit
# "python <skript>.py" gestartet hast.

import argparse
import time
from datetime import datetime

from comfy import (
    load_workflow,
    einstellungen_auslesen,
    batches_erfassen,
    workflow_ausfuehren,
    protokoll_speichern,
    format_dauer,
    erstbild_dauer_laden,
)
from config import (
    WORKFLOW_QWEN,
    WORKFLOW_FLUX,
    INPUT_DIR,
    PREPROCESSED_DIR,
    PROMPTS_DIR,
    OUTPUT_DIR_FLUX1,
    OUTPUT_PREPROCESSED_DIR_FLUX1,
)

NODES_QWEN = {
    "modellname": ("14", "model_name"),
}

NODES_FLUX1 = {
    "modellname": ("12", "unet_name"),
    "sample_steps": ("17", "steps"),
    "breite": ("5", "width"),
    "hoehe": ("5", "height"),
    "scheduler": ("17", "scheduler"),
    "sampler_name": ("16", "sampler_name"),
}

BILD_MUSTER = ["*.jpg", "*.jpeg", "*.png"]
PNG_MUSTER = ["*.png"]
TXT_MUSTER = ["*.txt"]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Führt die komplette Bild-Pipeline mit flux1 (dev) aus."
    )
    parser.add_argument(
        "--size",
        type=int,
        required=True,
        help="Kantenlänge für beide Preprocessing-Pässe (z. B. 384; "
        "Pflichtargument - Reals und KI-Bilder brauchen dieselbe Auflösung).",
    )
    parser.add_argument(
        "--name",
        default=None,
        help="Optionaler Name für die Protokoll-Datei (ohne Endung). "
        "Ohne Angabe wird ein Zeitstempel verwendet.",
    )
    return parser.parse_args()


if __name__ == "__main__":

    args = parse_args()

    pipeline_start = time.perf_counter()

    protokoll = {
        "modell": "flux1",
        "groesse": args.size,
        "start": datetime.now().isoformat(timespec="seconds"),
        "ende": None,
        "gesamtdauer": None,
        "workflows": [],
    }

    # --- 1. Reals vorverarbeiten (preprocess_dataset.py) ---
    eintrag = {
        "workflow": "Reals vorverarbeiten (preprocess_dataset.py)",
        "einstellungen": {
            "skript": "preprocess_dataset.py",
            "input": INPUT_DIR,
            "output": PREPROCESSED_DIR,
            "size": args.size,
            "quality": 96,
            "subsampling": 0,
            "format": "PNG",
        },
        "batches": batches_erfassen(INPUT_DIR, BILD_MUSTER),
    }

    schritt_start = time.perf_counter()
    workflow_ausfuehren(
        "preprocess_dataset.py",
        argumente=[
            "--input", INPUT_DIR,
            "--output", PREPROCESSED_DIR,
            "--size", str(args.size),
        ],
    )
    eintrag["dauer"] = format_dauer(time.perf_counter() - schritt_start)

    protokoll["workflows"].append(eintrag)

    # --- 2. Prompt generieren ---
    workflow = load_workflow(WORKFLOW_QWEN)
    eintrag = {
        "workflow": "Prompt generieren",
        "einstellungen": einstellungen_auslesen(workflow, NODES_QWEN),
        "batches": batches_erfassen(PREPROCESSED_DIR, PNG_MUSTER),
    }

    schritt_start = time.perf_counter()
    workflow_ausfuehren("workflow_prompt_generieren.py")
    eintrag["dauer"] = format_dauer(time.perf_counter() - schritt_start)

    protokoll["workflows"].append(eintrag)

    # --- 3. Bild generieren (flux1) ---
    workflow = load_workflow(WORKFLOW_FLUX)
    eintrag = {
        "workflow": "Bild generieren (flux1)",
        "einstellungen": einstellungen_auslesen(workflow, NODES_FLUX1),
        "batches": batches_erfassen(PROMPTS_DIR, TXT_MUSTER),
    }

    schritt_start = time.perf_counter()
    workflow_ausfuehren("workflow_bild_generieren_flux1.py")
    eintrag["dauer"] = format_dauer(time.perf_counter() - schritt_start)
    eintrag["dauer_erstes_bild"] = erstbild_dauer_laden()

    protokoll["workflows"].append(eintrag)

    # --- 4. KI-Bilder nachverarbeiten (preprocess_dataset.py) ---
    eintrag = {
        "workflow": "KI-Bilder nachverarbeiten (preprocess_dataset.py)",
        "einstellungen": {
            "skript": "preprocess_dataset.py",
            "input": OUTPUT_DIR_FLUX1,
            "output": OUTPUT_PREPROCESSED_DIR_FLUX1,
            "size": args.size,
            "quality": 96,
            "subsampling": 0,
            "format": "PNG",
        },
        "batches": batches_erfassen(OUTPUT_DIR_FLUX1, PNG_MUSTER),
    }

    schritt_start = time.perf_counter()
    workflow_ausfuehren(
        "preprocess_dataset.py",
        argumente=[
            "--input", OUTPUT_DIR_FLUX1,
            "--output", OUTPUT_PREPROCESSED_DIR_FLUX1,
            "--size", str(args.size),
        ],
    )
    eintrag["dauer"] = format_dauer(time.perf_counter() - schritt_start)

    protokoll["workflows"].append(eintrag)

    protokoll["ende"] = datetime.now().isoformat(timespec="seconds")
    protokoll["gesamtdauer"] = format_dauer(time.perf_counter() - pipeline_start)

    print(f"\nGesamtdauer: {protokoll['gesamtdauer']}")

    pfad = protokoll_speichern(protokoll, args.name, modell_praefix="einstellungen_flux1")
    print(f"\nProtokoll gespeichert unter: {pfad}")

    print("\n=== Gesamte Pipeline (flux1) abgeschlossen ===")
