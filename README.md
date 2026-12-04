Dieses Repository wurde im Rahmen einer Maturaarbeit erstellt. Es dient zur Erstellung eines Datensatzes für das Training eines Bilderkennungsmodell. Es werden echte Bilder in die Pipeline eingespiesen und komprimiert. Anschliessend wird eine Bildbeschreibung erstellt, welche für die Erstellung eines KI-Duplikat mithilfe eines Diffussionsmodell dient. Danach werden die KI-Duplikate komprimiert und auf das gleiche Format wie die echten Bilder im ersten Schritt gebracht. Die Ausgabe der echten (fertig und komprimierten) Bilder  befindet sich im Ordner input\_preprocessed und die Ausgabe der (fertig und komprimierten) KI-Duplikate befinden sich im Ordner output\_preprocessed. Für die Ausführung der Python-Dateien ist die Software Comfy-UI nötig. Zudem müssen folgende vier Diffusionsmodelle heruntergeladen werden;





&#x20;

* https://huggingface.co/black-forest-labs/FLUX.1-schnell.
* https://huggingface.co/black-forest-labs/FLUX.1-dev.
* https://huggingface.co/black-forest-labs/FLUX.2-klein-9B.
* https://huggingface.co/stabilityai/stable-diffusion-3.5-large. 



