# Understanding Debt Auditor (UDA)

[中文](README.zh.md) | **Deutsch** | [English](README.md)

**[Diese Einführung als Webseite lesen](https://stardatacraft.github.io/understanding-debt-auditor/docs/de/)** | **[Selbst ausprobieren (interaktiv)](https://stardatacraft.github.io/understanding-debt-auditor/docs/de/play/)**

## Alle Tests bestanden. Hätten Sie es bemerkt?

```diff
- if age < 0:
+ if age <= 0:
```

In dieser Zeile kam ein einziges Zeichen hinzu. Sie stammt aus itsdangerous, einer Python-Bibliothek, die Tokens signiert, zum Beispiel für Links zum Zurücksetzen von Passwörtern. `age` gibt an, vor wie vielen Sekunden ein Token signiert wurde.

**Die Bibliothek hat 297 Tests. Wie viele schlagen jetzt fehl? Raten Sie zuerst.**

<details>
<summary>Antwort anzeigen</summary>

**Es schlägt keiner fehl.** Alle 297 laufen weiterhin durch. Trotzdem würde ein Token mit Zeitlimit nun abgelehnt, wenn es noch in der Sekunde geprüft wird, in der es signiert wurde. Der Fehler käme und ginge und wäre deshalb schwer zu finden. Die echte Bibliothek ist korrekt. Geändert wurde nur eine Kopie.

</details>

## Grün heißt nicht verstanden

Stellen Sie sich ein Haus vor, dessen Elektriker längst weggezogen ist. Jede Lampe brennt. Was Sie nicht wissen, merken Sie erst an dem Tag, an dem Sie etwas ändern müssen.

KI schreibt Code, Analysen und Fachartikel inzwischen schneller, als irgendjemand sie lesen kann. Sie funktionieren, also werden sie benutzt. Die Lücke zwischen dem, was Ihnen gehört, und dem, was Sie erklären, prüfen oder reparieren könnten, ist die **Verständnisschuld**.

Sie müssen nicht jede Zeile verstehen. Es kommt auf die wenigen an, die wichtig sind und über die sonst nichts wacht.

## So findet UDA diese Zeilen

1. **Eine Sache ändern.** UDA kopiert Ihr Projekt und ändert in der Kopie eine einzige Entscheidung, etwa eine Grenze, einen Standardwert oder eine Prüfung. Ihre eigenen Dateien bleiben unverändert.
2. **Ihre Tests ausführen.** Schlägt ein Test fehl, ist die Entscheidung abgesichert. Laufen alle durch, könnte ein Fehler an dieser Stelle unbemerkt bleiben.
3. **Sie fragen.** Aus den ungesicherten Entscheidungen werden kurze Übungen. Sie sagen voraus, was eine Änderung bewirkt, und sehen dann, was wirklich passiert ist.

## Das kommt oft vor, auch bei gut getestetem Code

![Ein Zeichen geändert, alle 297 Tests bestanden. In vier Projekten übersahen die Tests eine Änderung bei 64 von 139 Entscheidungen.](docs/img/result-de.png)

Eine übersehene Änderung kann auch harmlos sein. 26 wurden einzeln geprüft: 24 waren echte Lücken, jeweils durch einen Test belegt. Die anderen beiden ändern nichts am Ergebnis.

## Was als Verstehen zählt

Wer eine gute Erklärung liest, hat das Gefühl, verstanden zu haben. Deshalb zählt Lesen bei UDA nicht. Es zählt nur, was Sie tun.

| Aspekt | Die Frage | So zeigen Sie es |
|--|--|--|
| Reichweite | Was hängt von dieser Entscheidung ab? | Aus einer Liste auswählen |
| Ursache | Was passiert, wenn sie sich ändert? | Vorhersagen, dann vergleichen |
| Prüfung | Woran würden Sie einen Fehler erkennen? | Einen Test schreiben, der ihn bemerkt |
| Reparatur | Wo steckt der Fehler? | Einen in der Kopie versteckten Fehler finden |
| Gründe | Warum wurde es so gemacht? | Die Stelle nennen oder sagen, dass kein Grund angegeben ist |

- Solange Sie nichts beantwortet haben, sagt UDA nichts darüber, was Sie wissen.
- „Ich bin nicht sicher“ gilt nie als falsch.
- Nachweise verlieren mit der Zeit an Gewicht. Ändert sich der zugehörige Code, zählen sie nur noch halb.

## Was wir noch nicht wissen

- **Ob es beim Lernen hilft.** Bisher hat niemand an einer Studie teilgenommen. Der Studienplan steht, wurde aber noch nicht umgesetzt.
- **Wie gut die Reihenfolge ist.** In zwei zurückgehaltenen Testprojekten enthielten die ersten zehn Plätze anfangs nur 17 % und 25 % der vorab notierten Entscheidungen. Eine zufällige Reihenfolge erreicht 10 % bis 12 %.
- **Ob es einer unabhängigen Prüfung standhält.** Werkzeug, Vorablisten und die Tests, die die Lücken belegen, stammen vom selben KI-Modell.
- UDA analysiert nur Python und braucht Linux, um den Code eines Projekts sicher auszuführen.

## Im eigenen Projekt ausprobieren

Sie brauchen Python 3.11 oder neuer. Ein Konto, ein API-Schlüssel oder ein KI-Modell ist nicht nötig. Klonen Sie dieses Repository und führen Sie dann aus:

```bash
python -m venv .venv && . .venv/bin/activate
pip install ".[run]"
uda doctor                       # prüft, was die Sandbox wirklich blockiert

uda audit path/to/repo --python path/to/project/venv/bin/python
uda session 10                   # Plan für die nächsten zehn Minuten
uda do EXPERIMENT_ID             # erst die Frage; Hinweise und Antwort nur auf Wunsch
uda serve                        # dasselbe auf einer lokalen Webseite
uda report --out audit.html      # Bericht zum Lesen, ohne Antworten
```

`--python` ist ein Python-Interpreter, der pytest und die Testabhängigkeiten des Projekts enthält.

Um Projektcode auszuführen, brauchen Sie Linux. Unter macOS und Windows verwenden Sie `--no-exec`, dann wird der Code nur gelesen. Getestet wurde UDA bisher nur unter Linux mit Python 3.13.

### Eine Frage in jedem Pull Request

Kopieren Sie [examples/understanding.yml](examples/understanding.yml) in das Verzeichnis `.github/workflows/` Ihres Projekts und passen Sie die Zeile an, die Ihre Abhängigkeiten installiert. Jeder Pull Request erhält dann einen Kommentar mit eingeklappter Antwort. [Ein echtes Beispiel](https://github.com/StarDataCraft/understanding-debt-auditor/pull/1).

### Nur prüfen, was die KI neu geschrieben hat

```bash
uda audit REPO --patch change.diff
```

Änderungen, die UDA nicht lesen konnte, listet es auf. Sehen Sie sich diese bitte selbst an.

## Mehr erfahren

- [Alle Befehle und Schritte zum Nachvollziehen](README.md#set-up) (Englisch)
- [Das Modell der Verständnisschuld und die Bewertung](docs/MODEL.md) (Englisch)
- [Forschungsbericht: Ergebnisse, Fehlschläge, Grenzen](docs/RESEARCH_REPORT.md) (Englisch)
- [Geplante Studie mit Menschen](docs/STUDY_PROTOCOL.md) (Englisch)

Open Source unter der MIT-Lizenz.
