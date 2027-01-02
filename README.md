# Stromtipp

Jeden Morgen die Stunde zwischen 8 und 22 Uhr, in der der Strom im westlichen Mittelfranken am klimafreundlichsten ist, als Kalenderabo.

## Kalender abonnieren

Adresse: `https://raw.githubusercontent.com/f8jjrzjycn-netizen/stromtipp/main/strom.ics`

Auf dem iPhone: Kalender öffnen, unten auf „Kalender“, dann „Hinzufügen“ und „Kalenderabonnement hinzufügen“. Adresse einfügen und abonnieren.

Der Termin bringt einen Hinweis um 7 Uhr mit. Kommt er nicht, in der Kalender-App unter „Kalender“ auf das i neben „Strom-Sweetspot“ tippen und die Hinweise einschalten.

Für **Google Kalender** gibt es eine eigene Datei mit drei Tagen Vorschau, weil Google Abos nur etwa einmal am Tag abruft. Am Computer diesen Link öffnen und bestätigen:

`https://www.google.com/calendar/render?cid=webcal://raw.githubusercontent.com/f8jjrzjycn-netizen/stromtipp/main/google.ics`

Den Hinweis um 7 Uhr übernimmt Google nicht, Benachrichtigungen lassen sich dort in den Einstellungen des Kalenders festlegen.

## So wird gerechnet

1. Solar- und Windstrom der Region aus der Wettervorhersage des DWD an bis zu acht Punkten, dazu Biogas als fester Wert.
2. Vergleich mit dem geschätzten Verbrauch der Region. Den Tagesverlauf liefert die Verbrauchsprognose für Deutschland.
3. Was die Region nicht selbst deckt, kommt aus dem deutschen Strommix.

Die Uhrzeiten sind verlässlicher als die Prozentwerte: Gemessene Live-Werte der Region fließen nicht ein.

## CO₂-Wert

Der Wert am Termin ist eine Schätzung in Gramm CO₂-Äquivalent pro kWh, mit Vorketten, also auch mit der Herstellung der Anlagen. Deshalb ist er selbst bei 100 % Ökostrom nicht null.

| Strom aus | g pro kWh | Herkunft |
|---|---|---|
| Sonne | 56 | Umweltbundesamt |
| Wind an Land | 18 | Umweltbundesamt |
| Biogas | 150 | Annahme innerhalb der Spanne des Umweltbundesamts |
| Deutscher Strommix 2025 | 406 | Umweltbundesamt |

Für den zugekauften Teil gilt je Stunde der Ökostrom-Anteil in Deutschland: 45 g für Ökostrom und 850 g für den Rest (Annahmen, die zum Jahreswert 2025 passen). Deckt die Region in mehreren Stunden alles selbst, gewinnt die Stunde mit dem größten Überschuss.

## Automatik

GitHub startet `stromtipp.py` automatisch: abends für den nächsten Tag und morgens zweimal mit der neuesten Vorhersage. Das Ergebnis steht in `strom.ics`, `google.ics` und `heute.json`.

## Quellen

- Wetter: Deutscher Wetterdienst, abgerufen über [Bright Sky](https://brightsky.dev)
- Verbrauch: Bundesnetzagentur | [SMARD.de](https://www.smard.de)
- Deutscher Strommix: [Energy-Charts](https://www.energy-charts.info), Fraunhofer ISE
- CO₂-Werte: Umweltbundesamt, [Climate Change 62/2026](https://www.umweltbundesamt.de/system/files/medien/11850/publikationen/2026-12/62_2026_CC.pdf) und [16/2026](https://www.umweltbundesamt.de/system/files/medien/11850/publikationen/2026-03/16_2026_CC.pdf)
- Anlagen im Netzgebiet: Netzausbauplan 2026 der N-ERGIE Netz GmbH (Entwurf), Bestand 2025
