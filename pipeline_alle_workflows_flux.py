# Gemeinsame Pipeline fuer flux1, flux1_schnell und flux2_klein.
# Verarbeitung: input -> input_preprocessed -> prompts -> Modell-Workflow
# -> output -> output_preprocessed. Die Ordnerstruktur bleibt erhalten.
#
# Korrekturen:
#  - alias fuer den Ordner "flux_1" -> Modell "flux1" (alle Splits werden geladen)
#  - leere Modell-Ausgaben werden beim Komprimieren uebersprungen statt
#    preprocess_dataset.py mit Exit-Code 1 abzubrechen
#  - Ausgabe von flux2_klein heisst jetzt ueberall "flux2_klein" (statt "flux2-klein")
#
# Kompatibel mit dem Originalordner: Diese Datei zusammen mit
# config_alle_flux.py in den Ordner mit dem unveraenderten comfy.py und
# preprocess_dataset.py kopieren und von dort starten. Es werden keine
# neuen Skript-Argumente oder comfy.py-Funktionen bentigt.

import argparse
import time
from datetime import datetime
from pathlib import Path

from comfy import (
    load_workflow,
    einstellungen_auslesen,
    workflow_ausfuehren,
    protokoll_speichern,
    format_dauer,
    test_connection,
    bild_fuer_prompt_generieren,
    erstbild_dauer_speichern,
    erstbild_dauer_laden,
    print_time,
)
from config_alle_flux import (
    WORKFLOW_QWEN,
    WORKFLOW_FLUX,
    WORKFLOW_FLUX1_SCHNELL,
    WORKFLOW_FLUX2_KLEIN,
    INPUT_DIR,
    PREPROCESSED_DIR,
    PROMPTS_DIR,
    OUTPUT_DIR_FLUX1,
    OUTPUT_DIR_FLUX1_SCHNELL,
    OUTPUT_DIR_FLUX2_KLEIN,
    OUTPUT_PREPROCESSED_DIR_FLUX1,
    OUTPUT_PREPROCESSED_DIR_FLUX1_SCHNELL,
    OUTPUT_PREPROCESSED_DIR_FLUX2_KLEIN,
    QWEN_CUSTOM_PROMPT,
)

MODELLE = {
    "flux1": {
        "workflow": WORKFLOW_FLUX,
        "save_node_id": "26",
        "output": Path(OUTPUT_DIR_FLUX1),
        "output_preprocessed": Path(OUTPUT_PREPROCESSED_DIR_FLUX1),
        "nodes": {
            "modellname": ("12", "unet_name"),
            "sample_steps": ("17", "steps"),
            "breite": ("5", "width"),
            "hoehe": ("5", "height"),
            "scheduler": ("17", "scheduler"),
            "sampler_name": ("16", "sampler_name"),
        },
    },
    "flux1_schnell": {
        "workflow": WORKFLOW_FLUX1_SCHNELL,
        "save_node_id": "26",
        "output": Path(OUTPUT_DIR_FLUX1_SCHNELL),
        "output_preprocessed": Path(OUTPUT_PREPROCESSED_DIR_FLUX1_SCHNELL),
        "nodes": {
            "modellname": ("12", "unet_name"),
            "sample_steps": ("17", "steps"),
            "breite": ("5", "width"),
            "hoehe": ("5", "height"),
            "scheduler": ("17", "scheduler"),
            "sampler_name": ("16", "sampler_name"),
        },
    },
    "flux2_klein": {
        "workflow": WORKFLOW_FLUX2_KLEIN,
        "save_node_id": "9",
        "output": Path(OUTPUT_DIR_FLUX2_KLEIN),
        "output_preprocessed": Path(OUTPUT_PREPROCESSED_DIR_FLUX2_KLEIN),
        "nodes": {
            "modellname": ("68", "unet_name"),
            "sample_steps": ("48", "steps"),
            "breite": ("47", "width"),
            "hoehe": ("47", "height"),
            "sampler_name": ("16", "sampler_name"),
        },
    },
}

# Die Ordner in input/ und prompts/ muessen nicht exakt den Schluesseln in
# MODELLE entsprechen. Der Ordner "flux_1" enthaelt die Bilder fuer flux1.
MODELL_ALIASE = {
    "flux1": "flux1",
    "flux_1": "flux1",
    "flux1_schnell": "flux1_schnell",
    "flux2_klein": "flux2_klein",
}

BILD_MUSTER = {".jpg", ".jpeg", ".png"}


def modell_fuer_ordner(ordner_name: str):
    """Gibt den MODELLE-Schluessel fuer einen Modellordnernamen zurueck."""
    normalisiert = ordner_name.strip().lower().replace("-", "_")
    modell = MODELL_ALIASE.get(normalisiert)
    return modell if modell in MODELLE else None


def parse_args():
    parser = argparse.ArgumentParser(
        description="Gemeinsame Pipeline fuer flux1, flux1_schnell und flux2_klein."
    )
    parser.add_argument("--size", type=int, required=True,
                        help="Kantenlaenge fuer beide Preprocessing-Paesse.")
    parser.add_argument("--name", default=None,
                        help="Optionaler Name fuer das JSON-Protokoll.")
    parser.add_argument("--overwrite", action="store_true",
                        help="Vorhandene Preprocessing-Zieldateien ueberschreiben.")
    return parser.parse_args()


def bilddateien_rekursiv(root: Path):
    if not root.exists():
        return []
    return sorted((p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in BILD_MUSTER),
                  key=lambda p: p.relative_to(root).as_posix().lower())


def promptdateien_rekursiv(root: Path):
    if not root.exists():
        return []
    return sorted((p for p in root.rglob("*.txt") if p.is_file()),
                  key=lambda p: p.relative_to(root).as_posix().lower())


def generiere_prompts():
    from comfy import (
        load_workflow, set_custom_prompt, set_image_path,
        set_text_output_path, set_text_filename, submit_workflow,
        wait_until_finished,
    )

    input_root = Path(PREPROCESSED_DIR)
    prompts_root = Path(PROMPTS_DIR)
    prompts_root.mkdir(parents=True, exist_ok=True)
    custom_prompt = Path(QWEN_CUSTOM_PROMPT).read_text(encoding="utf-8")
    images = bilddateien_rekursiv(input_root)
    if not images:
        raise RuntimeError(f"Keine vorverarbeiteten Bilder gefunden: {input_root}")

    print(f"\nPrompt-Generierung: {len(images)} Bilder")
    for index, image in enumerate(images, 1):
        relative = image.relative_to(input_root)
        target_dir = prompts_root / relative.parent
        target_dir.mkdir(parents=True, exist_ok=True)
        print(f"Prompt {index}/{len(images)}: {relative.as_posix()}")

        workflow = load_workflow(WORKFLOW_QWEN)
        workflow = set_custom_prompt(workflow, "14", custom_prompt)
        workflow = set_image_path(workflow, "17", str(image.resolve()))
        workflow = set_text_output_path(workflow, "22", str(target_dir))
        workflow = set_text_filename(workflow, "22", image.stem)
        prompt_id = submit_workflow(workflow)
        wait_until_finished(prompt_id)


def generiere_bilder():
    prompts_root = Path(PROMPTS_DIR)
    prompts = promptdateien_rekursiv(prompts_root)
    if not prompts:
        raise RuntimeError(f"Keine Prompt-Dateien gefunden: {prompts_root}")

    # Der erste relative Pfadteil bestimmt das Modell; weitere Teile sind Batch-Unterordner.
    # "flux_1" wird dabei korrekt dem Modell "flux1" zugeordnet.
    passende_prompts = []
    for prompt in prompts:
        relative = prompt.relative_to(prompts_root)
        teile = relative.parts
        if not teile:
            continue
        modell = modell_fuer_ordner(teile[0])
        if modell is None:
            print(f"Uebersprungen (kein bekannter Modellordner): {relative.as_posix()}")
            continue
        passende_prompts.append((prompt, modell, Path(*teile[1:-1])))

    if not passende_prompts:
        raise RuntimeError("Keine Prompts in flux1, flux1_schnell oder flux2_klein gefunden.")

    anzahl_pro_modell = {name: 0 for name in MODELLE}
    for _prompt, modell, _batch_rel in passende_prompts:
        anzahl_pro_modell[modell] += 1
    print("Geladene Splits: " + ", ".join(
        f"{name}={anzahl_pro_modell[name]}" for name in MODELLE
    ))

    test_connection()
    start = time.perf_counter()
    erster_bild_zeit = None

    for index, (prompt, modell, batch_rel) in enumerate(passende_prompts, 1):
        info = MODELLE[modell]
        output_dir = info["output"] / batch_rel
        output_dir.mkdir(parents=True, exist_ok=True)
        relative = prompt.relative_to(prompts_root)
        print(f"Bild {index}/{len(passende_prompts)} [{modell}]: {relative.as_posix()}")
        bild_fuer_prompt_generieren(
            workflow_pfad=info["workflow"],
            save_node_id=info["save_node_id"],
            prompt_pfad=prompt,
            ausgabe_ordner=output_dir,
        )
        if erster_bild_zeit is None:
            erster_bild_zeit = time.perf_counter()

    ende = time.perf_counter()
    print_time(start, ende, False)
    if erster_bild_zeit is not None:
        print_time(start, erster_bild_zeit, True)
        erstbild_dauer_speichern(erster_bild_zeit - start)


def main():
    args = parse_args()
    if args.size < 1:
        raise SystemExit("--size muss groesser als 0 sein.")

    start = time.perf_counter()
    protocol = {
        "modell": "flux1 + flux1_schnell + flux2_klein",
        "groesse": args.size,
        "start": datetime.now().isoformat(timespec="seconds"),
        "ende": None,
        "gesamtdauer": None,
        "workflows": [],
    }

    # 1) Alle Modellordner gemeinsam vorverarbeiten; relative Struktur bleibt erhalten.
    input_root = Path(INPUT_DIR)
    preprocessed_root = Path(PREPROCESSED_DIR)
    step_start = time.perf_counter()
    workflow_ausfuehren("preprocess_dataset.py", argumente=[
        "--input", str(input_root), "--output", str(preprocessed_root),
        "--size", str(args.size), *( ["--overwrite"] if args.overwrite else [] ),
    ])
    protocol["workflows"].append({
        "workflow": "Originalbilder vorverarbeiten (alle Modellordner)",
        "input": str(input_root), "output": str(preprocessed_root),
        "size": args.size, "dauer": format_dauer(time.perf_counter() - step_start),
    })

    # 2) Alle vorverarbeiteten Bilder mit demselben Qwen-Workflow beschreiben.
    step_start = time.perf_counter()
    generiere_prompts()
    protocol["workflows"].append({
        "workflow": "Prompts generieren (alle Modellordner)",
        "qwen_workflow": WORKFLOW_QWEN,
        "input": str(preprocessed_root), "output": str(PROMPTS_DIR),
        "dauer": format_dauer(time.perf_counter() - step_start),
    })

    # 3) Modellabhängige Bildgenerierung (inkl. flux_1 -> flux1).
    step_start = time.perf_counter()
    generiere_bilder()
    protocol["workflows"].append({
        "workflow": "Bilder generieren (Workflow je Modellordner)",
        "modelle": {name: {"workflow": str(info["workflow"]),
                            "save_node_id": info["save_node_id"],
                            "output": str(info["output"])}
                    for name, info in MODELLE.items()},
        "dauer": format_dauer(time.perf_counter() - step_start),
        "dauer_erstes_bild": erstbild_dauer_laden(),
    })

    # 4) Alle generierten Modell-Ausgaben mit identischem Pass komprimieren.
    #    Leere Ausgabeordner (z. B. wenn ein Split keine Promps hatte) werden
    #    uebersprungen. Das verhindert den frueheren Exit-Code 1.
    step_start = time.perf_counter()
    komprimiert = []
    ohne_bilder = []
    for modell, info in MODELLE.items():
        source = info["output"]
        target = info["output_preprocessed"]
        if not bilddateien_rekursiv(source):
            print(f"\nKomprimierung uebersprungen ({modell}): keine Bilder in {source}")
            ohne_bilder.append(modell)
            continue
        print(f"\nKomprimiere {modell}: {source} -> {target}")
        workflow_ausfuehren("preprocess_dataset.py", argumente=[
            "--input", str(source), "--output", str(target),
            "--size", str(args.size),
            *( ["--overwrite"] if args.overwrite else [] ),
        ])
        komprimiert.append(modell)
    protocol["workflows"].append({
        "workflow": "Generierte Bilder nachverarbeiten (alle Modelle)",
        "size": args.size,
        "modelle": {name: {"input": str(info["output"]),
                            "output": str(info["output_preprocessed"])}
                    for name, info in MODELLE.items()},
        "komprimiert": komprimiert,
        "ohne_bilder": ohne_bilder,
        "dauer": format_dauer(time.perf_counter() - step_start),
    })

    protocol["ende"] = datetime.now().isoformat(timespec="seconds")
    protocol["gesamtdauer"] = format_dauer(time.perf_counter() - start)
    print(f"\nGesamtdauer: {protocol['gesamtdauer']}")
    path = protokoll_speichern(protocol, args.name, modell_praefix="einstellungen_flux_alle")
    print(f"Protokoll gespeichert unter: {path}")
    print("\n=== Gemeinsame Flux-Pipeline abgeschlossen ===")


if __name__ == "__main__":
    main()
