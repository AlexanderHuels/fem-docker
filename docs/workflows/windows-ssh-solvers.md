# FEM Docker – Solver-Aufrufe aus Windows PowerShell

Stand: 2026-12-13 | Repository: AlexanderHuels/fem-docker

## 1. Umgebung und Abnahmestand

| Komponente | Konfiguration |
|---|---|
| Windows | PowerShell + OpenSSH-Client |
| VM | Ubuntu 26.04, VirtualBox, SSH über NAT |
| SSH | `fem-vm` → `aleks@127.0.0.1:2222` |
| Rechenressourcen | 8 logische CPUs, 9.2 GiB RAM (13.12.2026) |
| Repository in VM | `/home/aleks/fem-docker` |
| Laufverzeichnisse | `/home/aleks/fem-runs` |
| CalculiX | `ale10tech/calculix-core:ccx2.23-spoolesmt-ubuntu24.04` |
| OpenRadioss | `ale10tech/openradioss-core:ubuntu24.04` (Dockerfile: latest-20260520) |
| OpenCourant | `ale10tech/opencourant-core:latest-20261011` |

OpenCourant-Basisdigest: `sha256:31f53aab37da92e77831e6d276280cac34dfa9b415d3e3f7d495c3b07b2b8093`.
Upstream-Commit: `cb760c206e346eff12161a2268b134ef9d48a4ef`.

Abnahmestand: Die vollständige Matrix `matrix-h8738juj` meldet 24/24 `PASS_NUMERIC`. CalculiX: 4/4 (1, 2, 4, 8 Threads); OpenRadioss und OpenCourant: jeweils 10/10 (seriell, SMP, MPI, Hybrid). Beide MPI-Runtimes wurden zusätzlich unabhängig mit zwei Prozessen getestet (OpenMPI 4.1.6 bzw. 4.1.2). Die gezielten 1×2-MPI-Solverläufe endeten mit Exit-Code 0, `NORMAL TERMINATION` und 16796 Zyklen. VTK/CSV: Format-Smoke-Test für beide expliziten Solver bestanden (zuvor dokumentierte Matrix `matrix-3b_v2obf`: je 3 VTK-Dateien und eine CSV). Die erfolgreiche Endmatrix wurde über PowerShell/SSH gestartet; der separate vollständige JSON-Bericht muss noch aus der VM übernommen werden. Die Matrix prüft numerische Referenzgrößen, nicht automatisch jede tatsächlich verwendete MPI-Rank-/Threadzahl. Die Ergebnisse sind modell- und versionsspezifisch; keine vollständige QA-Abnahme, kein Performancebenchmark und keine experimentelle Validierung. Starter-Warnung 100214 `/IOFLAG` ist im TWISBEAM-Test nicht blockierend. OpenRadioss mit TWISBEAM ist ein Kompatibilitätstest gegen die OpenCourant-Referenz.

Voraussetzungen: VM läuft, Docker-Images sind lokal vorhanden, die Skripte `scripts/run_ccx.sh` und `scripts/run_explicit.sh` befinden sich auf der VM. Letzteres ist das zuvor lokal angelegte gemeinsame Startskript; es ist nicht durch diese Dokumentation installiert. Alle nachfolgenden Befehle sind Windows-PowerShell-Befehle, sofern nicht anders angegeben. Komplexe Befehle mit verschachtelten Anführungszeichen werden bewusst in der interaktiven Linux-Shell ausgeführt, da Windows PowerShell 5.1 bei nativen Programmen innere doppelte Anführungszeichen verlieren kann.

## 2. SSH einrichten und prüfen

Datei `$HOME\.ssh\config` (kein `.txt`-Suffix):

```ssh-config
Host fem-vm
    HostName 127.0.0.1
    Port 2222
    User aleks
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

```powershell
ssh fem-vm 'hostname; whoami; nproc; free -h'
ssh fem-vm 'docker images; git -C ~/fem-docker status -sb'
```

Ohne Alias: `ssh -p 2222 aleks@127.0.0.1` (für SCP: `-P 2222`). `ssh fem-vm` öffnet eine interaktive Linux-Shell; `exit` kehrt zu Windows zurück. Für Batch-Rechnungen kein `-t` nötig. Mit `$LASTEXITCODE` den Exit-Code unmittelbar nach jedem SSH/SCP-Aufruf prüfen.

## 3. Workflow: Modell hochladen, rechnen, Ergebnisse abholen

Die Input-Dateien und sämtliche relativen Includes müssen im übertragenen Modellverzeichnis liegen. Ein frisches Verzeichnis pro Lauf verhindert, dass Restart-/Ausgabedateien wiederverwendet werden. Beispiel (lokales Modellverzeichnis mit `model.inp`):

```powershell
$run = '/home/aleks/fem-runs/E01/calculix-' + [guid]::NewGuid().ToString('N')
ssh fem-vm "mkdir -p '$run'"
if ($LASTEXITCODE -ne 0) { throw 'mkdir fehlgeschlagen' }
scp -r .\E01\calculix\* "fem-vm:${run}/"
if ($LASTEXITCODE -ne 0) { throw 'Upload fehlgeschlagen' }
ssh fem-vm "cd '$run' && OMP_NUM_THREADS=1 bash ~/fem-docker/scripts/run_ccx.sh model"
if ($LASTEXITCODE -ne 0) { throw 'Solver fehlgeschlagen' }
New-Item -ItemType Directory -Force .\results | Out-Null
scp -r "fem-vm:$run" .\results\
if ($LASTEXITCODE -ne 0) { throw 'Download fehlgeschlagen' }
```

Für die expliziten Solver `calculix` im lokalen und entfernten Verzeichnis durch `openradioss` bzw. `opencourant` ersetzen und den Startbefehl aus Abschnitt 5 verwenden. Decks: `model_0000.rad`, `model_0001.rad`. Relative Includes, ggf. versteckte Dateien, separat sicherstellen; das SCP-Wildcard-Beispiel erfasst keine versteckten Dateien zuverlässig. Bei komplexen Verzeichnisbäumen das ganze Verzeichnis statt `*` übertragen und in den entsprechenden Unterordner wechseln. `$run` ist ein Linux-Pfad, nicht der lokale Windows-Pfad. Keine Leerzeichen/Sonderzeichen in Jobnamen verwenden.

## 4. CalculiX: statisch/implizit, CCX-Input

Ein bereits vorhandenes Input-Deck wird aus seinem Arbeitsverzeichnis gerechnet. Beispiel mit dem analytischen Cube aus dem Repository:

In PowerShell `ssh fem-vm` eingeben; danach folgende Befehle **in der Linux-Shell** ausführen:

```bash
set -e; d=$(mktemp -d ~/fem-runs/ccx-ssh-XXXXXX); cp ~/fem-docker/tests/calculix/cube/cube.inp "$d/"; cd "$d"; echo "$PWD"; OMP_NUM_THREADS=2 bash ~/fem-docker/scripts/run_ccx.sh cube; cat cube.dat
```

Mit `exit` zu PowerShell zurückkehren.

Allgemein (jeweils in einem eigenen vorbereiteten Verzeichnis):

```powershell
ssh fem-vm 'cd ~/fem-runs/E01/ccx-t1 && OMP_NUM_THREADS=1 bash ~/fem-docker/scripts/run_ccx.sh model'
ssh fem-vm 'cd ~/fem-runs/E01/ccx-t2 && OMP_NUM_THREADS=2 bash ~/fem-docker/scripts/run_ccx.sh model'
ssh fem-vm 'cd ~/fem-runs/E01/ccx-t4 && OMP_NUM_THREADS=4 bash ~/fem-docker/scripts/run_ccx.sh model'
ssh fem-vm 'cd ~/fem-runs/E01/ccx-t8 && OMP_NUM_THREADS=8 bash ~/fem-docker/scripts/run_ccx.sh model'
```

Das Image enthält einen SPOOLES-MT-Build, keinen MPI-Solver. `OMP_NUM_THREADS` beeinflusst mehrere Berechnungsphasen; CCX kann für kleine Modelle weniger CPUs verwenden. Für getrennte Steuerung von SPOOLES, Steifigkeitsmatrix und Ergebnisberechnung können `CCX_NPROC_EQUATION_SOLVER`, `CCX_NPROC_STIFFNESS` und `CCX_NPROC_RESULTS` direkt an Docker übergeben werden. Der aktuelle Wrapper reicht diese Zusatzvariablen nicht durch. Beispiel (noch nicht lokal getestet):

In PowerShell `ssh fem-vm` eingeben; danach folgende Befehle **in der Linux-Shell** ausführen:

```bash
cd ~/fem-runs/E01/ccx-t4 && docker run --rm --user "$(id -u):$(id -g)" -e OMP_NUM_THREADS=4 -e CCX_NPROC_EQUATION_SOLVER=4 -e CCX_NPROC_STIFFNESS=4 -e CCX_NPROC_RESULTS=4 -e OPENBLAS_NUM_THREADS=1 -v "$PWD:/work" -w /work --entrypoint ccx ale10tech/calculix-core:ccx2.23-spoolesmt-ubuntu24.04 -i model
```

Mit `exit` zu PowerShell zurückkehren.

Keine allgemeine Aussage zu Performance oder zur numerischen Korrektheit aller CCX-Modelle aus dem Ein-Element-Test ableiten. Ausgaben: `.dat`, `.frd`, `.sta`, `.cvg` abhängig von Output-Requests. `.frd` kann z. B. in CGX oder PrePoMax gelesen werden.

## 5. OpenRadioss und OpenCourant: explizite Starter-/Engine-Decks

Gemeinsamer Wrapper: `bash ~/fem-docker/scripts/run_explicit.sh SOLVER JOB THREADS RANKS`. Die Reihenfolge ist **Threads pro MPI-Rank, dann Ranks**. `THREADS × RANKS <= 8` auf dieser VM. Die folgenden Verzeichnisse sind Beispiele, die vor der Ausführung mit Eingabedateien vorbereitet werden müssen.

### OpenRadioss

```powershell
ssh fem-vm 'cd ~/fem-runs/E01/or-t1-p1 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 1 1'
ssh fem-vm 'cd ~/fem-runs/E01/or-t2-p1 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 2 1'
ssh fem-vm 'cd ~/fem-runs/E01/or-t4-p1 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 4 1'
ssh fem-vm 'cd ~/fem-runs/E01/or-t8-p1 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 8 1'
ssh fem-vm 'cd ~/fem-runs/E01/or-t1-p2 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 1 2'
ssh fem-vm 'cd ~/fem-runs/E01/or-t1-p4 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 1 4'
ssh fem-vm 'cd ~/fem-runs/E01/or-t1-p8 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 1 8'
ssh fem-vm 'cd ~/fem-runs/E01/or-t2-p2 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 2 2'
ssh fem-vm 'cd ~/fem-runs/E01/or-t2-p4 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 2 4'
ssh fem-vm 'cd ~/fem-runs/E01/or-t4-p2 && bash ~/fem-docker/scripts/run_explicit.sh openradioss model 4 2'
```

### OpenCourant

```powershell
ssh fem-vm 'cd ~/fem-runs/E01/oc-t1-p1 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 1 1'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t2-p1 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 2 1'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t4-p1 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 4 1'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t8-p1 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 8 1'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t1-p2 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 1 2'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t1-p4 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 1 4'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t1-p8 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 1 8'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t2-p2 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 2 2'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t2-p4 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 2 4'
ssh fem-vm 'cd ~/fem-runs/E01/oc-t4-p2 && bash ~/fem-docker/scripts/run_explicit.sh opencourant model 4 2'
```

Weitere positive Kombinationen innerhalb des CPU-Budgets sind prinzipiell möglich, aber nicht Teil der verifizierten Matrix; die Matrix verwendet die üblichen Zweierpotenzen. Der Wrapper startet Starter mit `-np RANKS -nt THREADS` und je nach Ranks die SMP-Engine oder `mpiexec --bind-to none -np RANKS ... -nt THREADS`. Die tatsächliche Domain-/Threadanzahl im Listing kontrollieren; Deck-Einstellungen können relevant sein. Acht CPUs sind logische CPUs, keine Garantie für acht physische Kerne. Hybrid-/MPI-Runs können bei kleinen Modellen mehr Overhead als Nutzen verursachen.

### Starter und Engine getrennt, ohne Wrapper (fortgeschritten)

Beispiel OpenCourant, 1 Rank und 1 Thread; im selben vorbereiteten Verzeichnis, nacheinander:

In PowerShell `ssh fem-vm` eingeben; danach folgende Befehle **in der Linux-Shell** ausführen:

```bash
cd ~/fem-runs/E01/oc-manual && docker run --rm --user "$(id -u):$(id -g)" -e OMP_NUM_THREADS=1 -v "$PWD:/work" -w /work ale10tech/opencourant-core:latest-20261011 starter -i model_0000.rad -np 1 -nt 1
cd ~/fem-runs/E01/oc-manual && docker run --rm --user "$(id -u):$(id -g)" -e OMP_NUM_THREADS=1 -v "$PWD:/work" -w /work ale10tech/opencourant-core:latest-20261011 engine -i model_0001.rad -nt 1
```

Mit `exit` zu PowerShell zurückkehren.

Für OpenRadioss: Image `ale10tech/openradioss-core:ubuntu24.04`, Programme `starter_linux64_gf` und `engine_linux64_gf`. Für MPI sind die Engines `engine_ompi` bzw. `engine_linux64_gf_ompi` und die dazu passende Starter-Domainzahl zu verwenden. Fortsetzung/Restart mit weiteren Engine-Decks (`_0002.rad` usw.) erfordert gültige zusammengehörige Restart-Dateien und unveränderte passende Solver-Konfiguration; nicht vom Wrapper abgedeckt. Die Single-Precision-Binaries (`starter_sp`, `engine_sp`, `engine_ompi_sp` bzw. `_gf_sp`, `_gf_ompi_sp`) sind bei OpenCourant nachgewiesen vorhanden, bei OpenRadioss laut Release-Dokumentation vorgesehen. Sie werden bewusst nicht als verifiziert aufgeführt. Für Benchmarks Double Precision beibehalten.

## 6. Postprocessing

### OpenCourant: VTK und CSV

In PowerShell `ssh fem-vm` eingeben; danach folgende Befehle **in der Linux-Shell** ausführen:

```bash
cd ~/fem-runs/smoke/opencourant/data && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work ale10tech/opencourant-core:latest-20261011 anim_to_vtk TWISBEAMA003 > TWISBEAMA003.vtk && head -c 80 TWISBEAMA003.vtk
cd ~/fem-runs/smoke/opencourant/data && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work ale10tech/opencourant-core:latest-20261011 th_to_csv TWISBEAMT01 > time-history.stdout && find . -maxdepth 1 -type f \( -name "*.csv" -o -name "time-history.stdout" \) -ls
```

Mit `exit` zu PowerShell zurückkehren.

Die zweite Zeile ist eine Inspektion des Ausgabeformats, keine numerische Abnahme. Bei CSV-Konvertern können je nach Build Dateien erzeugt oder CSV-Daten über stdout ausgegeben werden. Vor Nutzung Header und numerische Zeilen überprüfen; falls stdout die CSV enthält, als `.csv` speichern. Bei `/TFILE/4` entsteht der für diesen Test verwendete T01-Typ. Weiter unten prüft das Matrixskript beide Varianten.

### OpenRadioss

Entsprechende Aufrufe mit `ale10tech/openradioss-core:ubuntu24.04`, `anim_to_vtk_linux64_gf` und `th_to_csv_linux64_gf`. Beispiel mit einem eigenen vorbereiteten und abgeschlossenen Modelllauf:

In PowerShell `ssh fem-vm` eingeben; danach folgende Befehle **in der Linux-Shell** ausführen:

```bash
cd ~/fem-runs/E01/or-t1-p1 && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work ale10tech/openradioss-core:ubuntu24.04 anim_to_vtk_linux64_gf modelA001 > modelA001.vtk && head -c 80 modelA001.vtk
cd ~/fem-runs/E01/or-t1-p1 && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" -w /work ale10tech/openradioss-core:ubuntu24.04 th_to_csv_linux64_gf modelT01 > time-history.stdout
```

Mit `exit` zu PowerShell zurückkehren.

Die Umleitung `>` erfolgt in der Linux-Shell, nicht in Windows PowerShell. Dies ist insbesondere für binäre VTK-Daten relevant. Die VTK-Dateien können in ParaView/PyVista gelesen werden. CSV-Header, Zeitachse und Werte ggf. mit einem unabhängigen Referenzsignal verifizieren. Ein Header-Test allein validiert keine physikalischen Felder.

## 7. Automatisierte Abnahme der Betriebsarten

Die zugehörige Datei `verify_solver_matrix.py` unter `scripts/` ablegen. Python 3 auf der VM und beide Wrapper sind Voraussetzung. Die vorhandenen Input-Decks werden in frische, voneinander getrennte Laufverzeichnisse kopiert. Kein Netzdownload während der Testläufe erforderlich. Das TWISBEAM-Modell steht unter CC BY-NC 4.0, bleibt im Upstream-Checkout und darf nur entsprechend der Lizenz verwendet werden; keine Verteilung über dieses Repository.

```powershell
ssh fem-vm 'python3 ~/fem-docker/scripts/verify_solver_matrix.py --quick'
ssh fem-vm 'python3 ~/fem-docker/scripts/verify_solver_matrix.py'
# Einzelner Solver:
ssh fem-vm 'python3 ~/fem-docker/scripts/verify_solver_matrix.py --solver opencourant'
```

Die vollständige Matrix enthält 24 Läufe (4 CCX, 10 OpenRadioss, 10 OpenCourant). Läufe werden nacheinander ausgeführt, nicht gleichzeitig. Nicht verfügbare CPU-Konfigurationen werden übersprungen. Die geprüfte numerische Toleranz ist für CCX 0.01% relativ, für TWISBEAM 0.1% relativ (zusätzliche absolute Toleranzen bei Nullgrößen). Dies sind projektspezifische Smoke-Kriterien, keine offiziellen QA-Toleranzen. Die Prüfung erwartet Zyklus 16750; bei abweichenden Schrittfolgen muss zeitbasiert verglichen werden. Unterschiedliche MPI-Reduktionsreihenfolgen können Rundungsabweichungen erzeugen.

Das Skript schreibt `summary.json` mit Status, Image-IDs, Referenzgrößen, Pfaden und ausgewählten Parallelisierungs-Logzeilen in `~/fem-runs/verification/matrix-*`. `PASS_NUMERIC` bezieht sich ausschließlich auf die geprüften Referenzgrößen; tatsächliche Rank-/Threadzahl bei den expliziten Solvern separat aus `parallel_evidence` und Listing bestätigen. VTK-/CSV-Formatprüfung erfolgt nur beim seriellen Lauf des jeweiligen expliziten Solvers; keine inhaltliche Postprocessing-Verifikation.

In PowerShell `ssh fem-vm` eingeben; danach folgende Befehle **in der Linux-Shell** ausführen:

```bash
d=$(ls -dt ~/fem-runs/verification/matrix-* | head -1); cat "$d/summary.json"
```

Mit `exit` zu PowerShell zurückkehren.

Referenz CCX: Ux=4.7619047619e-4 mm, Sxx=100 MPa, RFx=-100 N. TWISBEAM: Cycle=16750, Time=0.019960, DT=1.1910e-6, IE=4.3760e-3, KE-T=1.2400e-3, KE-R=1.1970e-4, EW=5.7370e-3, MASERR=0, critical element=65. Warnung 100214 dokumentieren. Full QA suite, experimental validation, bitwise reproducibility and parallel speedup are outside this scope.

## 8. Abnahmeprotokoll und MPI-Fehlerbehebung

| Threads × MPI-Ranks | CalculiX | OpenRadioss | OpenCourant |
|---|---|---|---|
| 1 × 1 | PASS | PASS | PASS |
| 2 × 1 | PASS | PASS | PASS |
| 4 × 1 | PASS | PASS | PASS |
| 8 × 1 | PASS | PASS | PASS |
| 1 × 2 | n/a | PASS | PASS |
| 1 × 4 | n/a | PASS | PASS |
| 1 × 8 | n/a | PASS | PASS |
| 2 × 2 | n/a | PASS | PASS |
| 2 × 4 | n/a | PASS | PASS |
| 4 × 2 | n/a | PASS | PASS |

Quelle: Terminalausgabe der erfolgreichen Matrix `matrix-h8738juj`. PASS bedeutet hier `PASS_NUMERIC` nach den projektspezifischen Kriterien des Testskripts. Details des finalen JSON-Berichts separat archivieren.

Ursache der vorherigen MPI-Fehler: `nproc` berücksichtigt `OMP_NUM_THREADS`; der Wrapper hatte deshalb bei gesetzter Threadzahl fälschlich zu wenige verfügbare CPUs gemeldet. Die erfolgreiche Korrektur in `scripts/run_explicit.sh` lautet:

```bash
if (( THREADS * RANKS > $(env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc) )); then
```

Diagnose aus PowerShell:

```powershell
ssh fem-vm 'nproc; OMP_NUM_THREADS=1 nproc; OMP_NUM_THREADS=1 env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc'
```

Beobachtet: 8, 1, 8. Kein Neubau der Docker-Images erforderlich. Die beiden direkten MPI-Tests mit zwei Ranks endeten normal (OpenRadioss 11.51 s / 115 MB; OpenCourant 11.27 s / 110 MB); keine belastbare Speedup-Aussage aus einem einzelnen kleinen Modelllauf.

Den erfolgreichen Bericht aus PowerShell abholen:

```powershell
scp fem-vm:/home/aleks/fem-runs/verification/matrix-h8738juj/summary.json .\solver-matrix-h8738juj.json
```

## 9. Git-Integration

Aus Windows per SCP hochladen (aus dem Downloadverzeichnis):

```powershell
ssh fem-vm 'mkdir -p ~/fem-docker/docs/workflows ~/fem-docker/scripts'
scp .\windows-ssh-solvers.md fem-vm:/home/aleks/fem-docker/docs/workflows/
scp .\verify_solver_matrix.py fem-vm:/home/aleks/fem-docker/scripts/
ssh fem-vm 'git -C ~/fem-docker status -sb'
```

In der VM den Branch `feature/opencourant-integration` bestätigen, `git diff` prüfen, anschließend nur die vorgesehenen Dateien aufnehmen. Falls `reference.dat` von `.gitignore` ausgeschlossen wird, ausschließlich die bekannte geprüfte Referenzdatei explizit mit `git add -f` aufnehmen. Keine Solver-Outputs oder Upstream-Modelle pauschal hinzufügen. Nach realer Ausführung der Matrix die Ergebnisse (Status/Abweichungen/Limitierungen) dokumentieren, committen und pushen. PR: https://github.com/AlexanderHuels/fem-docker/compare/main...feature/opencourant-integration?expand=1 . GitHub-Schreibzugriff aus ChatGPT war zuvor mit HTTP 403 blockiert.

## Quellen

- Lokale Terminalausgaben der VM vom 13.12.2026, insbesondere CalculiX `cube.dat`, OpenCourant `TWISBEAM_0001.out` und `ref.extract`.
- Repository: https://github.com/AlexanderHuels/fem-docker/tree/feature/opencourant-integration
- CalculiX: https://www.dhondt.de/ ; Parallelisierung (ältere Handbuchfassung, allgemeine Thread-Variablen): https://www.feacluster.com/CalculiX/ccx_2.18/doc/ccx/node3.html
- OpenRadioss: https://github.com/OpenRadioss/OpenRadioss/blob/main/INSTALL.md ; https://github.com/OpenRadioss/OpenRadioss/blob/main/RELEASES.md
- OpenCourant: https://opencourant.org/downloads/ ; https://github.com/OpenCourant/OpenCourant/tree/latest-20261011/qa-tests/miniqa/SMOKE_TEST
- Konverter: https://github.com/OpenCourant/Tools ; https://github.com/OpenRadioss/Tools
- Windows SSH: https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-overview
- Docker Bind Mounts: https://docs.docker.com/engine/storage/bind-mounts/
- GNU Coreutils (nproc und OpenMP-Variablen): https://www.gnu.org/software/coreutils/manual/html_node/nproc-invocation.html
- QA-Modell-Lizenz: https://creativecommons.org/licenses/by-nc/4.0/
