# Understanding Debt Auditor (UDA)

[中文](README.zh.md) | **Deutsch** | [English](README.md) | [Als Webseite lesen](https://stardatacraft.github.io/understanding-debt-auditor/docs/de/) | [Selbst ausprobieren](https://stardatacraft.github.io/understanding-debt-auditor/docs/de/play/)

## Der Code läuft. Versteht ihn noch jemand?

- **Warum.** KI schreibt Code schneller, als Menschen ihn lesen können. Er funktioniert, also wird er benutzt. Doch niemand kann sicher sagen, warum er funktioniert und wo er versagen würde.
- **Was.** Understanding Debt Auditor (UDA) ist ein kostenloses Werkzeug. Es findet die Entscheidungen in einem Programm, die kein Test absichert, und fragt Sie danach.
- **Ergebnis.** In vier bekannten Open-Source-Projekten änderte UDA 139 Entscheidungen, jede für sich. Bei 64 davon bemerkten die Tests der Projekte nichts.
- **Grenzen.** UDA zeigt, wo die Lücken sind, aber nicht, welche am wichtigsten ist. Ob es Menschen hilft, ihren Code zu verstehen, wurde noch nicht geprüft.

## Gefunden in einem echten, neuen Projekt

![Zwei Fassungen von evenhand vergleichen dieselben Befehle. Das Original meldet +19.2%, die Fassung mit einem geänderten Zeichen +218.9%. Beide bestehen alle 48 Tests.](docs/img/field-test-de.png)

UDA lief über evenhand, ein neues Werkzeug, das misst, welcher von zwei Befehlen schneller ist. Dessen Tests prüfen die Statistik gründlich. Die Zahl, die Menschen lesen, prüfen sie überhaupt nicht. Auch UDA lag daneben: Zuerst behauptete es, kein Test benutze eine bestimmte Datei. Das war für alle 29 dort genannten Entscheidungen falsch. [Was UDA fand und wo es falsch lag (Englisch)](docs/FIELD_TEST.md)

## Warum es dieses Projekt gibt

Angenommen, eine KI schreibt für Sie eine Funktion. Sie läuft, alle Tests sind grün, und Sie übernehmen sie. Drei Monate später sieht ein Ergebnis falsch aus. Sie öffnen den Code und stellen fest, dass Sie ihn nicht erklären können, obwohl es Ihrer ist.

So entsteht eine Lücke zwischen dem, was Ihnen gehört, und dem, was Sie erklären, prüfen oder reparieren könnten. Wir nennen sie **Verständnisschuld**. Wie bei geliehenem Geld spüren Sie anfangs nichts davon, und fällig wird sie im ungünstigsten Moment.

Das ist nicht nur eine Vermutung. In [einer randomisierten Studie von Anthropic](https://arxiv.org/abs/2601.20245) lernten Entwickler eine neue Programmbibliothek kennen. Im anschließenden Test erreichten sie mit KI-Hilfe 50 %, ohne KI-Hilfe 67 %. Es kam darauf an, wie sie die KI nutzten: Wer ihr immer wieder Fragen stellte, behielt mehr.

Jede Zeile zu lesen ist keine Lösung, dafür ist es zu viel. Die Frage hinter diesem Projekt lautet deshalb: **Welche wenigen Stellen muss ein Mensch wirklich verstehen?**

## Die Idee: etwas ändern und sehen, wer es bemerkt

Zu Programmen gehören Tests, kleine Prüfungen, die automatisch laufen. Macht man etwas kaputt und ein Test schlägt fehl, dann schützt Sie der Test. Macht man etwas kaputt und alle Tests laufen trotzdem durch, dann kann nur ein Mensch den Fehler bemerken, der diese Stelle versteht. Genau diese Stellen sucht UDA.

Ein echtes Beispiel stammt aus itsdangerous, einer Python-Bibliothek, die Tokens signiert, etwa für Links zum Zurücksetzen von Passwörtern. `age` gibt an, vor wie vielen Sekunden ein Token signiert wurde. UDA fügte ein einziges Zeichen hinzu:

```diff
- if age < 0:
+ if age <= 0:
```

**Die Bibliothek hat 297 Tests. Was schätzen Sie, wie viele schlugen fehl?**

<details>
<summary>Antwort anzeigen</summary>

Keiner. Alle 297 liefen weiterhin durch. Trotzdem würde ein Token mit Zeitlimit nun abgelehnt, wenn es noch in der Sekunde geprüft wird, in der es signiert wurde. Hätte eine KI die Zeile so geschrieben, hätten die Tests Sie nicht gewarnt. Die echte Bibliothek ist korrekt. Geändert wurde nur eine Kopie.

</details>

## Was getan wurde

1. **Aufschreiben, was wichtig ist.** Für fünf Open-Source-Projekte wurden je 10 bis 12 besonders wichtige Entscheidungen notiert, noch bevor es das Werkzeug gab. So ließ es sich an etwas messen, das es nicht selbst beeinflusst hatte.
2. **Das Werkzeug bauen.** UDA liest ein Projekt, sucht Entscheidungen wie Grenzen, Standardwerte und Prüfungen heraus, ändert sie einzeln in einer Kopie und führt nach jeder Änderung die Tests aus.
3. **An echten Projekten anwenden.** UDA lief auf allen fünf. Die Zahlen unten stammen aus den vier Projekten, deren eigene Tests sich ausführen ließen.
4. **Die Aussagen des Werkzeugs prüfen.** 26 Stellen, die UDA als ungeschützt gemeldet hatte, wurden einzeln untersucht. Für 24 entstand ein neuer Test, der beim Original durchläuft und bei der Änderung fehlschlägt.
5. **Dorthin bringen, wo entschieden wird.** UDA kann seine Frage jetzt auf GitHub stellen, direkt unter einem Änderungsvorschlag und bevor ihn jemand annimmt.

## Was dabei herauskam

### 1. Tests übersehen viel, auch in guten Projekten

Von 139 geänderten Entscheidungen blieben 64 unbemerkt. Jede Markierung steht für eine Entscheidung.

![In vier Projekten übersahen die Tests eine Änderung bei 64 von 139 Entscheidungen: rank_bm25 27 von 28, tenacity 16 von 40, itsdangerous 11 von 31, cachetools 10 von 40.](docs/img/result-de.png)

### 2. Die Lücken sind echt

Von den 26 untersuchten Stellen wurden 24 durch einen Test belegt. Die anderen beiden Änderungen wirken sich nicht auf das Ergebnis aus.

### 3. UDA findet die wichtigen Entscheidungen, ordnet sie aber schlecht

Es fand 75 % bis 100 % der vorab notierten Entscheidungen. In den zwei zurückgehaltenen Testprojekten standen anfangs aber nur 17 % und 25 % davon unter den ersten zehn. Eine zufällige Reihenfolge erreicht 10 % bis 12 %.

### 4. Der Risikowert zeigt nicht, wo Fehler auftreten werden

In zehn alten Ständen von fünf Projekten wurden Funktionen nach dem Risikowert von UDA geordnet und mit späteren Fehlerkorrekturen verglichen. Dabei steht 0,5 für bloßes Raten und 1 für perfekt: UDA erreichte 0,58. Wer einfach die längsten Funktionen auswählt, erreicht 0,69. Unter ähnlich langen Funktionen war UDA nicht besser als Raten. Der Wert stammte hier nur aus dem Lesen des Codes, ohne Testläufe.

### 5. Ob es Menschen hilft, weiß noch niemand

Bisher hat niemand an einer Studie teilgenommen. Ein Studienplan liegt vor.

## Fazit

**Bestandene Tests zeigen nicht, dass jemand den Code versteht.** Sie zeigen nur, dass nichts von dem kaputt ist, was sie prüfen.

UDA kann Ihnen schon heute mit Belegen zeigen, an welchen Stellen Ihre Tests schweigen würden. Nutzen Sie es als Liste der Stellen, die Sie sich ansehen sollten, bevor Sie von KI geschriebenen Code übernehmen. Die Reihenfolge der Liste sollten Sie dabei nicht beachten.

Benutzen Sie es nicht, um Menschen zu benoten oder Fehler vorherzusagen. Beides kann es nicht. Außerdem stammen Werkzeug, Listen und Prüfungen vom selben KI-Modell. Eine unabhängige Prüfung steht also noch aus.

<!-- The text above comes from site/content.py. Edit it there and run: python site/build.py -->

## Selbst ausprobieren

UDA analysiert Python-Projekte. Sie brauchen Python 3.11 oder neuer und Linux, um den Code eines Projekts sicher auszuführen. Ein Konto, ein API-Schlüssel oder ein KI-Modell ist nicht nötig.

Nach der Analyse macht UDA aus den ungeschützten Stellen Übungen von 3 bis 12 Minuten. Sie sagen voraus, was eine Änderung bewirkt, und sehen dann, was wirklich passiert ist. Klonen Sie dieses Repository und führen Sie dann aus:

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
