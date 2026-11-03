# pipeline_alle_workflows_sd35.py
#
# Wie pipeline_alle_workflows_flux1.py, aber der dritte Schritt
# nutzt Stable Diffusion 3.5 Large (fp8)
# (workflow_bild_generieren_sd35.py, Ergebnisse unter OUTPUT_DIR_SD35).
#
# Pipeline-Schritte:
#   1. preprocess_dataset.py  (Reals vorverarbeiten)
#   2. workflow_prompt_generieren.py  (Caption via Qwen3-VL)
#   3. workflow_bild_generieren_sd35.py  (Diffusion, 1024x1024)
#   4. preprocess_dataset.py  (KI-Bilder nachverarbeiten)
#
# Die Zielgröße (--size) muss mitgegeben werden und gilt für beide
# Preprocessing-Pässe. Ohne --size bricht das Skript mit Fehlermeldung ab.
#
# Beispiel: python pipeline_alle_workflows_sd35.py --size 384 --name testlauf_sd35_1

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
    WORKFLOW_SD35,
    INPUT_DIR,
    PREPROCESSED_DIR,
    PROMPTS_DIR,
    OUTPUT_DIR_SD35,
    OUTPUT_PREPROCESSED_DIR_SD35,
)

NODES_QWEN = {
    "modellname": ("14", "model_name"),
}

# SD3.5-spezifisch: zusätzlich zum Standard-Mapping werden proktokoliert
#   shift    ("18", "shift")   ModelSamplingSD3 (3.0 ist Official-Wert für Large)
#   cfg      ("22", "cfg")     CFGGuider (4.5 Official-Default)
#   negativ  ("7",  "text")    Negativ-Prompt-Text (bewusst leer, Fairness zu Flux)
NODES_SD35 = {
    "modellname": ("12", "unet_name"),
    "sample_steps": ("17", "steps"),
    "breite": ("5", "width"),
    "hoehe": ("5", "height"),
    "scheduler": ("17", "scheduler"),
    "sampler_name": ("16", "sampler_name"),
    "shift": ("18", "shift"),
    "cfg": ("22", "cfg"),
    "negativ": ("7", "text"),
}

BILD_MUSTER = ["*.jpg", "*.jpeg", "*.png"]
PNG_MUSTER = ["*.png"]
TXT_MUSTER = ["*.txt"]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Führt die komplette Bild-Pipeline mit SD 3.5 Large aus."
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
        "modell": "sd3.5-large",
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

    # --- 3. Bild generieren (SD 3.5 Large) ---
    workflow = load_workflow(WORKFLOW_SD35)
    eintrag = {
        "workflow": "Bild generieren (SD 3.5 Large)",
        "einstellungen": einstellungen_auslesen(workflow, NODES_SD35),
        "batches": batches_erfassen(PROMPTS_DIR, TXT_MUSTER),
    }

    schritt_start = time.perf_counter()
    workflow_ausfuehren("workflow_bild_generieren_sd35.py")
    eintrag["dauer"] = format_dauer(time.perf_counter() - schritt_start)
    eintrag["dauer_erstes_bild"] = erstbild_dauer_laden()

    protokoll["workflows"].append(eintrag)

    # --- 4. KI-Bilder nachverarbeiten (preprocess_dataset.py) ---
    eintrag = {
        "workflow": "KI-Bilder nachverarbeiten (preprocess_dataset.py)",
        "einstellungen": {
            "skript": "preprocess_dataset.py",
            "input": OUTPUT_DIR_SD35,
            "output": OUTPUT_PREPROCESSED_DIR_SD35,
            "size": args.size,
            "quality": 96,
            "subsampling": 0,
            "format": "PNG",
        },
        "batches": batches_erfassen(OUTPUT_DIR_SD35, PNG_MUSTER),
    }

    schritt_start = time.perf_counter()
    workflow_ausfuehren(
        "preprocess_dataset.py",
        argumente=[
            "--input", OUTPUT_DIR_SD35,
            "--output", OUTPUT_PREPROCESSED_DIR_SD35,
            "--size", str(args.size),
        ],
    )
    eintrag["dauer"] = format_dauer(time.perf_counter() - schritt_start)

    protokoll["workflows"].append(eintrag)

    protokoll["ende"] = datetime.now().isoformat(timespec="seconds")
    protokoll["gesamtdauer"] = format_dauer(time.perf_counter() - pipeline_start)

    print(f"\nGesamtdauer: {protokoll['gesamtdauer']}")

    pfad = protokoll_speichern(protokoll, args.name, modell_praefix="einstellungen_sd35")
    print(f"\nProtokoll gespeichert unter: {pfad}")

    print("\n=== Gesamte Pipeline (SD 3.5 Large) abgeschlossen ===")
