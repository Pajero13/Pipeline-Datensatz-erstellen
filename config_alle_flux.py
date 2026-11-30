"""Zentrale Konfiguration für die gemeinsame Flux-Pipeline.

Die Verzeichnisse sind relativ zu BASE_DIR. Standardmässig wird das
ursprüngliche Projektverzeichnis verwendet (dort liegen input/, workflows/
usw.). Falls dieses nicht mehr existiert, wird der Ordner dieser Datei
verwendet, damit die kopierten Skripte auch direkt aus Standardprojekt
laufen.

Korrektur: OUTPUT_PREPROCESSED_DIR_FLUX2_KLEIN heisst jetzt "flux2_klein"
(statt vorher "flux2-klein").
"""
from pathlib import Path

# Projektwurzel: Ordner, in dem die Pipeline-Daten liegen.
_PROJEKT_VERZEICHNIS = Path(
    r"C:\Users\Andrin\Documents\Maturaarbeit_W11WS16\parktisches_Experiment\Datensatz\Daten\Pipeline-Datensatz-erstellen"
)
BASE_DIR = (
    _PROJEKT_VERZEICHNIS
    if _PROJEKT_VERZEICHNIS.is_dir()
    else Path(__file__).resolve().parent
)

# ComfyUI-Workflows (JSON-Dateien)
WORKFLOW_QWEN = str(BASE_DIR / "workflows" / "qwen_prompt.json")
WORKFLOW_FLUX = str(BASE_DIR / "workflows" / "flux1_generate_image.json")
WORKFLOW_FLUX1_SCHNELL = str(BASE_DIR / "workflows" / "flux1_schnell_generate_image.json")
WORKFLOW_FLUX2_KLEIN = str(BASE_DIR / "workflows" / "flux2_klein_generate_image.json")

# Eingaben: Bilder liegen in input/flux1 (bzw. input/flux_1),
# input/flux1_schnell und input/flux2_klein.
INPUT_DIR = str(BASE_DIR / "input")

# Gemeinsamer Preprocessing-Ordner; Unterordnerstruktur aus input bleibt erhalten
PREPROCESSED_DIR = str(BASE_DIR / "input_preprocessed")

# Prompt-Dateien werden mit derselben Unterordnerstruktur abgelegt
PROMPTS_DIR = str(BASE_DIR / "prompts")
QWEN_CUSTOM_PROMPT = str(BASE_DIR / "config" / "qwen_custom_prompt.txt")

# Modellspezifische Bildausgaben
OUTPUT_DIR_FLUX1 = str(BASE_DIR / "output" / "flux1")
OUTPUT_DIR_FLUX1_SCHNELL = str(BASE_DIR / "output" / "flux1_schnell")
OUTPUT_DIR_FLUX2_KLEIN = str(BASE_DIR / "output" / "flux2_klein")

# Modellspezifisches zweites Preprocessing-Ergebnis
OUTPUT_PREPROCESSED_DIR_FLUX1 = str(BASE_DIR / "output_preprocessed" / "flux1")
OUTPUT_PREPROCESSED_DIR_FLUX1_SCHNELL = str(BASE_DIR / "output_preprocessed" / "flux1_schnell")
OUTPUT_PREPROCESSED_DIR_FLUX2_KLEIN = str(BASE_DIR / "output_preprocessed" / "flux2_klein")
