# Zero Export Limiter

[English](README.md) · [Français](README.fr.md) · **Deutsch**

Home-Assistant-Integration, die die Netzeinspeisung nahe null hält, indem sie
das **nicht persistente Leistungslimit** eines oder mehrerer
Mikro-Wechselrichter anpasst (Hoymiles über OpenDTU oder AhoyDTU, oder jeder
Wechselrichter, der sein Leistungslimit in Watt als `number`-Entität
bereitstellt).

Sie läuft als native, asynchrone Regelschleife statt als Automation, wird
vollständig über die Oberfläche eingerichtet und bietet einen
**Beobachtungsmodus**, um sie gefahrlos neben der bestehenden Lösung zu
testen.

> [!WARNING]
> Verwenden Sie nur ein **nicht persistentes** Limit. Ein persistentes Limit
> mehrmals täglich zu schreiben verschleißt den Flash-Speicher des
> Wechselrichters. Die Integration lehnt Entitäten ab, die persistent
> aussehen, kann aber nicht jeden Fall erkennen: prüfen Sie Ihre Auswahl.

## Funktionsweise

- **Eine gemeinsame Obergrenze für alle Module.** Ein Wechselrichter mit
  mehreren Eingängen verteilt sein Limit gleichmäßig auf seine MPPT-Eingänge.
  Die Integration berechnet daher eine einzige Obergrenze pro Modul `c` und
  setzt jeden Wechselrichter auf `Eingänge × c`. Kein Wechselrichter hat
  Vorrang.
- **Bei Einspeisung** wird `c` exakt berechnet („Water-Filling“ über alle
  Module aller aktiven Wechselrichter), sodass die Netzleistung auf die
  Zielreserve zurückgeht. In diesem Fall kann ein Limit nur sinken.
- **Bei Netzbezug** mit gedrosselten Modulen wird ein kurzes
  Bestätigungsfenster abgewartet und der kleinste Bezug verwendet, damit kurze
  Lasten ignoriert werden. Danach werden nur die Wechselrichter mit
  gedrosselten Modulen erhöht, um `Bedarf / Anzahl gedrosselter Module` pro
  Modul.
- **Ignorierte Wechselrichter**: nicht erreichbar, nicht produzierend oder
  Limit nicht lesbar.
- **Befehlsverfolgung**: Der letzte Befehl gilt als aktuelles Limit, bis der
  Wechselrichter ihn bestätigt. Das verhindert doppelte Korrekturen, wenn die
  Limit-Entität verzögert ist. Eine Einschwingzeit verhindert Erhöhungen auf
  Basis veralteter Messwerte.
- **Frische Messwerte**: Nach einem Befehl wartet die nächste Berechnung
  (höchstens 15 s), bis die Wechselrichter ihre neue Leistung melden. Der
  Netzsensor reagiert zuerst, und das Mischen neuer und alter Werte führt zu
  Überkorrekturen. Eine Einspeisung über der Schwelle für sofortige Einspeisung
  wird nie verzögert.

## Sicherheit

- **Netzsensor verloren**: Ist er nicht verfügbar oder meldet nichts mehr,
  werden die Limits eingefroren. Nach einer einstellbaren Zeit wird eine
  Aktion ausgeführt: auf ein Rückfall-Limit absenken (Standard: Minimum),
  Limits unverändert lassen oder auf Maximum setzen.
- **Befehlsrate**: höchstens *N* Befehle pro Minute und Wechselrichter
  (Standard 6). Schwingungen werden erkannt und gemeldet.
- **Grenzen**: Minimal- und Maximal-Limit werden immer eingehalten.
- **Aktion beim Stoppen**: Beim Beenden von Home Assistant, beim Ausschalten
  der Regelung oder beim Wechsel in den Beobachtungsmodus werden die Limits
  auf Maximum gesetzt. Abschaltbar.
- **Reparaturen**: Meldungen für eine persistent aussehende Limit-Entität und
  für einen seit mehr als 10 Minuten verlorenen Netzsensor.

## Voraussetzungen

- Home Assistant 2025.3 oder neuer (2026.3 oder neuer für die Anzeige des
  Symbols).
- Ein Netzleistungssensor, der häufig aktualisiert: ideal alle paar Sekunden;
  Lücken von mehr als einer Minute verlangsamen die Regelung.
- Pro Wechselrichter ein **nicht persistentes** Leistungslimit als
  `number`-Entität in Watt. Mit OpenDTU über MQTT ist das meist
  `number.<wechselrichter>_limit_nonpersistent_absolute`. Limits in Prozent
  werden nicht unterstützt.
- Empfohlen: ein DC-Leistungssensor pro Eingang, damit gedrosselte Module
  genau erkannt werden, sowie Binärsensoren *erreichbar* / *produziert*.

## Installation

### HACS (benutzerdefiniertes Repository)

1. HACS → ⋮ → *Benutzerdefinierte Repositories* → hinzufügen
   `https://github.com/kiteman44/ha-zero-export-limiter`, Kategorie *Integration*.
2. **Zero Export Limiter** installieren und Home Assistant neu starten.

### Manuell

`custom_components/zero_export_limiter` in den Ordner
`config/custom_components` kopieren und Home Assistant neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → Zero Export Limiter*

1. **Netzmessung.** Entweder:
   - ein oder mehrere vorzeichenbehaftete Leistungssensoren (+ Bezug,
     − Einspeisung). Mit einem Sensor pro Phase wird die Summe geregelt;
   - getrennte Bezugs- und Einspeisesensoren (z. B. die Bezugs- und
     Einspeisewerte eines Smart Meters).

   Die Option *Vorzeichen umkehren* ist vorhanden, kW werden automatisch
   umgerechnet.
2. **Einstellungen**: Zielreserve, Zeiten, Sicherheit. Die Standardwerte
   passen für die meisten Anlagen.
3. **Wechselrichter hinzufügen** (für jeden Wechselrichter wiederholen):
   - **Pflicht**: Name, nicht persistente Limit-Entität (W), Maximalleistung,
     Anzahl MPPT-Eingänge, AC-Leistungssensor;
   - **optional**: minimales Limit (Standard 3 % des Maximums), ein
     DC-Leistungssensor pro Eingang, Sensor für die gesamte DC-Leistung (für
     die Wirkungsgradschätzung), Binärsensoren *erreichbar* und *produziert*,
     Schwellen.

   Ohne Sensoren pro Eingang wird die AC-Leistung gleichmäßig auf die Eingänge
   aufgeteilt.

Die Integration startet im **Beobachtungsmodus**. Stellen Sie die Auswahl
*Modus* auf *Aktiv*, wenn Sie mit ihren Entscheidungen zufrieden sind.

Einstellungen lassen sich später über *Konfigurieren* ändern, jeder
Wechselrichter über sein eigenes Menü *Neu konfigurieren*.

### Seitenleisten-Panel

Die Integration fügt der Seitenleiste eine Seite **Zero Export Limiter**
hinzu (nur für Administratoren). Sie zeigt:

- ein Live-Schema der Energieflüsse zwischen Modulen, Wechselrichtern, Haus
  und Netz, mit dem aktuellen Limit jedes Wechselrichters, in fünf Stilen,
  die direkt darüber wählbar sind (der Stil *Haus* folgt auch der Sonne und
  Ihrer Wetter-Entität, falls vorhanden);
- den Tagesverlauf von Netzleistung und Erzeugung sowie die eingespeiste
  Energie;
- die Steuerelemente *Modus* und *Regelung*;
- alle Einstellungen, nach Zweck gruppiert, mit einer verständlichen
  Erklärung, der Wirkung eines höheren oder niedrigeren Werts und dem
  empfohlenen Wert;
- die Einstellungen der einzelnen Wechselrichter.

Änderungen werden geprüft und dann alle zusammen oder gar nicht gespeichert;
die Integration lädt neu und regelt weiter. Das Panel schreibt selbst nie ein
Wechselrichter-Limit. Einen Wechselrichter hinzufügen oder die Netzsensoren
ändern geht weiterhin über *Einstellungen → Geräte & Dienste*. Die
Animationen folgen der Systemeinstellung *Bewegung reduzieren* und lassen
sich unten auf der Seite ein- und ausschalten.

### Übersicht der Einstellungen

| Einstellung | Standard | Bedeutung |
|---|---|---|
| Zielreserve | 15 W | Angestrebte Netzleistung. Positiv = kleinen Bezug halten, damit nichts eingespeist wird. |
| Änderungsschwelle | 20 W | Eine mindestens so große Netzänderung löst eine Berechnung aus. |
| Auswertungsintervall | 10 s | Intervall der periodischen Prüfung. |
| Periodische Abweichung | 40 W | Die periodische Prüfung greift nur, wenn das Netz mindestens so weit vom Ziel entfernt ist… |
| Erzwungene Auswertung | 30 s | …oder wenn so lange keine Berechnung stattfand. |
| Anfangsverzögerung | 5 s | Wartezeit vor dem Eingreifen, damit sich die Messung stabilisiert. |
| Sofortige Reaktion (Einspeisung / Bezug) | 150 W / 1000 W | Darüber entfällt die Anfangsverzögerung. |
| Bezugsbestätigung | 10 s | Ein Bezug muss so lange anhalten, bevor ein Limit erhöht wird (kurze Lasten werden ignoriert). |
| Einschwingzeit | 5 s | So lange nach einem Befehl keine Erhöhung an diesen Wechselrichter. |
| Max. Befehle pro Minute | 6 (1–8) | Pro Wechselrichter. Schützt Wechselrichter und Funkverbindung. |
| Netzsensor verloren nach | 180 s | So lange stumm oder nicht verfügbar = verloren. |
| Bei Verlust des Netzsensors | Auf Rückfall-Limit absenken | Oder *Limits unverändert lassen* oder *Limits auf Maximum setzen*. |
| Rückfall-Limit | 0 % | Prozent der Maximalleistung, nie unter dem Minimal-Limit des Wechselrichters. |
| Beim Stoppen der Integration | Limits auf Maximum setzen | Oder *Limits unverändert lassen*. |
| Anfangsmodus | Beobachtung | Modus beim Einrichten der Integration. |
| Wirkungsgrad (erweitert) | 0,95 (0,85–1,00) | AC/DC-Wirkungsgradschätzung zur Umrechnung der Modulleistung in AC. |
| Minimale DC-Leistung (erweitert) | 50 W | Darunter wird der Standard-Wirkungsgrad verwendet. |

Pro Wechselrichter (Abschnitt *Schwellen*) hängen die Standardwerte davon ab,
ob Sensoren pro Eingang eingerichtet sind:

| Schwelle | Sensoren pro Eingang | Nur AC-Leistung |
|---|---|---|
| Minimale Absenkung | 8 W | 10 W |
| Minimale Erhöhung | 20 W | 10 W |
| Modul gesättigt, wenn näher als | 8 W | 15 W |
| … oder näher als (% seines Anteils) | 10 % | 12 % |

## Umstieg von einer Automation oder einem Skript

1. Lassen Sie Ihre bestehende Automation laufen.
2. Fügen Sie die Integration im **Beobachtungsmodus** mit denselben
   Wechselrichtern hinzu. Sie berechnet und protokolliert die Befehle, die sie
   senden würde, ohne etwas zu senden.
3. Vergleichen Sie nach einem sonnigen Tag mit Einspeisung beide Regler mit
   `tools/compare_reference.py` (siehe [Entwicklung](#entwicklung)) oder
   anhand der Sensoren *Berechnetes Limit* neben Ihren Limit-Entitäten.
4. Deaktivieren Sie Ihre Automation und stellen Sie dann den *Modus* auf
   **Aktiv**. Lassen Sie niemals beide denselben Wechselrichter steuern.
5. Zurück: *Modus* auf *Beobachtung* stellen (die Limits gehen auf Maximum)
   und die Automation wieder aktivieren.

## Entitäten

| Entität | Beschreibung |
|---|---|
| Modus (Auswahl) | `Beobachtung` (nur berechnen und protokollieren) / `Aktiv` |
| Regelung (Schalter) | Schaltet die Regelung ein oder aus |
| Limits auf Maximum setzen (Taste) | Nur im aktiven Modus |
| Status | regelt, beobachtet, Leerlauf, Netzmessung nicht verfügbar, deaktiviert, Befehlsrate begrenzt |
| Netzleistung, Erzeugung | Für die Regelung verwendete Netto-Netzleistung, gesamte AC-Erzeugung |
| Drosselung aktiv (binär) | Ein Teil der Erzeugung wird durch ein Limit zurückgehalten |
| Limit-Reserve | Σ (Max − Limit): Obergrenze der gedrosselten Leistung |
| Verfügbarer Überschuss (minimal) | Aktuelle Einspeisung: nutzbare Leistung ohne Netzbezug |
| Letzte Entscheidung | Zeitpunkt des letzten Befehls, alle Details als Attribute |
| Befehle heute, Heute eingespeiste Energie | Tageszähler |
| Pro Wechselrichter | Berechnetes Limit, geregelt, verfolgtes Limit, gesättigte Module, Wirkungsgrad, letzter Befehl, Befehle letzte Stunde, schwingt |

*Drosselung aktiv*, *Limit-Reserve* und *Verfügbarer Überschuss* sind für
eigene Automationen gedacht, etwa um den Ladestrom eines E-Autos schrittweise
zu erhöhen, solange die Erzeugung gedrosselt ist.

## Protokolle

```yaml
logger:
  logs:
    custom_components.zero_export_limiter: debug
```

Auf Stufe `info` wird jede Entscheidung, die einen Befehl sendet (oder im
Beobachtungsmodus senden würde), in einer Zeile protokolliert.

## FAQ

**Warum eine Integration statt einer Automation?**
Die Regellogik ist dieselbe, aber die Integration hält ihren Zustand im
Speicher (letzter Befehl, Bestätigung, Einschwingzeit, Bestätigungsfenster,
Befehlsrate), behandelt Sensorausfälle und Neustarts ausdrücklich, wird über
die Oberfläche eingerichtet und ist durch automatische Tests abgedeckt. Eine
Automation lässt sich schneller anpassen, ist aber schwerer zu lesen, zu
testen und zu teilen.

**Ist sie schneller als eine Automation?**
Mit den Standardwerten nicht, sie bilden eine bewährte Automation nach. Die
Reaktionszeit wird von der Hardware begrenzt: der Aktualisierungsrate des
Zählers und dem Wechselrichter, der einige Sekunden braucht, um ein neues
Limit zu empfangen, anzuwenden und zu bestätigen. Anfangsverzögerung und
Bezugsbestätigung lassen sich verkürzen, aber schneller als der
Wechselrichter zu reagieren lässt das Limit schwingen. Mit dem
Beobachtungsmodus und den Sensoren *Letzter Befehl* / *Verfolgtes Limit*
sehen Sie, wie schnell Ihre Wechselrichter reagieren.

**Wird in den Flash-Speicher des Wechselrichters geschrieben?**
Nur wenn Sie eine persistente Limit-Entität wählen, was die Einrichtung zu
verhindern versucht. Verwenden Sie das nicht persistente Limit.

**Was passiert bei einem Neustart von Home Assistant?**
Beim Beenden werden die Limits auf Maximum gesetzt (außer *Beim Stoppen der
Integration* steht auf *Limits unverändert lassen*). Beim Start werden Modus
und Regelungsschalter wiederhergestellt, und die Regelung läuft mit dem ersten
Netzmesswert weiter.

**Kann ich den Überschuss für ein E-Auto, einen Warmwasserbereiter oder eine
Batterie nutzen?**
Die Integration begrenzt nur die Erzeugung. Nutzen Sie die Entitäten
*Drosselung aktiv*, *Limit-Reserve* und *Verfügbarer Überschuss* in eigenen
Automationen, um eine Last zu starten oder zu erhöhen; die Integration hebt
die Limits dann von selbst an, wenn der Verbrauch steigt.

**Funktioniert es mit einer Batterie oder einem Hybrid-Wechselrichter?**
Gesteuert werden nur Wechselrichter mit Leistungslimit. Eine Batterie, die
aus der Einspeisung lädt oder den Bezug deckt, wirkt ebenfalls auf die
Netzleistung: Beide Regler können sich gegenseitig stören. Diese
Konfiguration ist nicht getestet.

**Ein- oder dreiphasig?**
Beides. Mit einem Sensor pro Phase wird die **Summe** geregelt. Wenn Ihr
Zähler oder Vertrag die Einspeisung pro Phase ohne Saldierung zählt, kann
eine Phase noch einspeisen, während eine andere bezieht.

**Mehrere Wechselrichter unterschiedlicher Größe?**
Ja. Sie werden gemeinsam über die Modul-Obergrenze geregelt, sodass alle
Module gleichmäßig gedrosselt werden, egal an welchem Wechselrichter sie
hängen.

## Fehlersuche

| Symptom | Zu prüfen |
|---|---|
| Status „Leerlauf“ | Kein Wechselrichter aktiv: nicht erreichbar, produziert nicht oder Limit nicht lesbar. Nachts normal. |
| Status „Netzmessung nicht verfügbar“ | Der Netzsensor ist nicht verfügbar oder seit der eingestellten Zeit stumm. |
| Status „Befehlsrate begrenzt“ | Die maximale Befehlsanzahl pro Minute wurde erreicht. Oft ein Zeichen von Schwingung. |
| *Schwingt* ist an | Das Limit geht ständig auf und ab: Schwellen oder Zielreserve erhöhen oder die Aktualisierungsrate des Zählers prüfen. |
| *Berechnetes Limit* bleibt leer | Es war noch kein Befehl nötig, oder der Wechselrichter ist nicht aktiv. |
| Wechselrichter bei der Einrichtung abgelehnt | Die Limit-Entität sieht persistent aus, ist in %, oder wird bereits von einem anderen Wechselrichter verwendet. |

Fügen Sie einer Fehlermeldung die **Diagnosedaten** bei (Integrationsseite →
⋮): Entitäts-IDs werden darin unkenntlich gemacht.

## Einschränkungen

- Limits in Prozent und persistente Limits werden nicht unterstützt.
- Ein Regler pro Home-Assistant-Instanz.
- Die Regelung braucht einen ausreichend schnellen Netzsensor; bei
  Aktualisierungen im Minutentakt oder seltener wird Einspeisung verspätet
  korrigiert.
- Einspeisung pro Phase (ohne Saldierung) wird nicht phasenweise geregelt.

## Entfernen

Löschen Sie die Integration unter *Einstellungen → Geräte & Dienste*. Mit der
Standard-Aktion beim Stoppen gehen die Limits auf Maximum. Entfernen Sie sie
dann aus HACS (oder löschen Sie `custom_components/zero_export_limiter`) und
starten Sie Home Assistant neu.

## Entwicklung

Siehe Abschnitt *Development* im [englischen README](README.md#development):
reine Regellogik in `algorithm.py`, Wiedergabe echter, anonymisierter Tage,
Werkzeuge für Verlaufsexport, Vergleich, Übersetzungen und Symbol.

## Lizenz

MIT
