# Stromtipp

Jeden Morgen die Stunde zwischen 8 und 22 Uhr, in der der Strom im westlichen Mittelfranken am klimafreundlichsten ist, als Kalenderabo.

## Kalender abonnieren

Adresse: `https://raw.githubusercontent.com/f8jjrzjycn-netizen/stromtipp/main/strom.ics`

Auf dem iPhone: Kalender öffnen, unten auf „Kalender“, dann „Hinzufügen“ und „Kalenderabonnement hinzufügen“. Adresse einfügen und abonnieren.

## So wird gerechnet

1. Solar- und Windstrom der Region aus der Wettervorhersage des DWD an bis zu acht Punkten, dazu Biogas als fester Wert.
2. Vergleich mit dem geschätzten Verbrauch der Region. Den Tagesverlauf liefert die Verbrauchsprognose für Deutschland.
3. Was die Region nicht selbst deckt, kommt aus dem deutschen Strommix.

Die Uhrzeiten sind verlässlicher als die Prozentwerte: Gemessene Live-Werte der Region fließen nicht ein.

GitHub startet `stromtipp.py` automatisch: abends für den nächsten Tag und morgens zweimal mit der neuesten Vorhersage. Das Ergebnis steht in `strom.ics` und `heute.json`.

## Quellen

- Wetter: Deutscher Wetterdienst, abgerufen über [Bright Sky](https://brightsky.dev)
- Verbrauch: Bundesnetzagentur | [SMARD.de](https://www.smard.de)
- Deutscher Strommix: [Energy-Charts](https://www.energy-charts.info), Fraunhofer ISE
- Anlagen im Netzgebiet: Netzausbauplan 2026 der N-ERGIE Netz GmbH (Entwurf), Bestand 2025
