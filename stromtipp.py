#!/usr/bin/env python3
"""Stromtipp

Findet die Stunde zwischen 8 und 22 Uhr, in der der Strom im westlichen
Mittelfranken am klimafreundlichsten ist. Schreibt sie als Kalenderabo
(strom.ics), als heute.json und mit drei Tagen Vorschau für Google Kalender
(google.ics), weil Google Abos nur etwa einmal am Tag abruft.

Rechenweg: Solar- und Windstrom der Region aus der Wettervorhersage des DWD,
dazu Biogas, verglichen mit dem geschätzten Verbrauch der Region. Was fehlt,
kommt aus dem deutschen Strommix. Braucht nur Python, keine Zugangsdaten.
"""
import json
import math
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ORDNER = Path(__file__).resolve().parent
BERLIN = ZoneInfo("Europe/Berlin")

# Wetterpunkte im Netzgebiet (Breite, Länge)
PUNKTE = [(49.29, 10.79), (49.38, 10.18), (49.55, 10.50), (49.03, 10.97),
          (49.50, 11.06), (49.66, 10.16), (48.89, 11.18), (49.11, 10.75)]
LAT, LON = 49.35, 10.65

# Anlagen im Netzgebiet in MW, Netzausbauplan 2026 der N-ERGIE Netz (Entwurf), Bestand 2025
SOLAR_DACH, SOLAR_FREI, WIND, BIOGAS = 1757, 2110, 783, 375
# Ausrichtung der Dächer: (Anteil, Neigung, Azimut), Süd = 0, Ost = -90, West = 90
DAECHER = [(.40, 35, 0), (.15, 30, -90), (.15, 30, 90), (.30, 10, 0)]
FREIFLAECHE = [(1, 22, 0)]
# Annahmen
SPITZE_REGION = 1100    # MW, Höchstlast der Region
SPITZE_DE = 76          # GW, Höchstlast in Deutschland
BIOGAS_AUSLASTUNG = .45
NABENHOEHE = 130        # m
SCHNEE_AUF_MODULEN = .5
# Treibhausgase in g CO2-Äquivalent je kWh, mit Vorketten (Herstellung der Anlagen, Brennstoffe)
CO2_SOLAR, CO2_WIND = 56, 18        # Umweltbundesamt, Climate Change 62/2026
CO2_BIOGAS = 150                    # Annahme: je nach Einsatzstoff -27 (Gülle) bis 195 (Energiepflanzen), gleiche Quelle
CO2_MIX_DE = 406                    # deutscher Strommix 2025, Climate Change 16/2026
CO2_OEKO_DE, CO2_REST_DE = 45, 850  # Annahme: passt bei 55 % Ökostrom zum Wert von 2025
VON, BIS = 8, 22
TAGE_IM_KALENDER = 30
HINWEIS_UM = 7          # Uhrzeit, zu der das iPhone auf den Termin hinweist
VORSCHAU_TAGE = 3       # zusätzliche Tage für Google Kalender


def hole(url, pausen=(5, 20, None)):
    """Lädt JSON. Nach jeder Pause folgt ein weiterer Versuch, None beendet."""
    for pause in pausen:
        try:
            anfrage = urllib.request.Request(url, headers={"User-Agent": "stromtipp (privates Kalenderabo)"})
            with urllib.request.urlopen(anfrage, timeout=40) as antwort:
                return json.load(antwort)
        except Exception as fehler:
            if pause is None:
                raise RuntimeError(f"{url}: {fehler}") from fehler
            time.sleep(pause)


def stunden(tag):
    """Beginn der 24 Stunden eines Tages in Berlin als Unix-Zeit."""
    return [int(datetime(tag.year, tag.month, tag.day, h, tzinfo=BERLIN).timestamp()) for h in range(24)]


# ---------------------------------------------------------------- Daten holen

def lade_wetter(tag):
    """Vorhersage aller Wetterpunkte vom Vortag bis zum letzten Vorschautag, nach Uhrzeit sortierbar."""
    punkte, fehler = {}, []
    for lat, lon in PUNKTE:
        try:
            d = hole(f"https://api.brightsky.dev/weather?lat={lat}&lon={lon}"
                     f"&date={tag - timedelta(days=1)}&last_date={tag + timedelta(days=VORSCHAU_TAGE + 2)}&tz=UTC")
            punkte[lat, lon] = {int(datetime.fromisoformat(w["timestamp"]).timestamp()): w for w in d["weather"]}
        except Exception as f:
            fehler.append(f"{lat},{lon}: {f}")
    return punkte, fehler


def wetter(tag, punkte):
    """Je Wetterstation 24 Einträge mit Strahlung (W/m2), Wind (m/s), Temperatur, Schneelage."""
    stationen, fehler = {}, []
    zeiten = stunden(tag)
    for (lat, lon), werte in punkte.items():
        try:
            # Schneelage ab dem Vortag verfolgen: Schneefall bei Frost bleibt liegen, über 2 Grad taut er
            reihe, lage, schnee = [], {}, False
            for z in sorted(werte):
                t = werte[z].get("temperature")
                if t is not None and t > 2:
                    schnee = False
                elif werte[z].get("condition") == "snow" and (t is None or t <= 0.5):
                    schnee = True
                lage[z] = schnee
            for h, z in enumerate(zeiten):
                w = werte[z + 3600]              # Werte gelten für die Stunde davor
                if w.get("wind_speed") is None:
                    raise ValueError(f"kein Wind um {h} Uhr")
                reihe.append(dict(solar=None if w.get("solar") is None else w["solar"] * 1000, wind=w["wind_speed"] / 3.6,
                                  temp=w.get("temperature") if w.get("temperature") is not None else 8,
                                  schnee=lage[z + 3600]))
            stationen[werte[zeiten[12] + 3600].get("source_id", (lat, lon))] = reihe
        except Exception as f:
            fehler.append(f"{lat},{lon}: {type(f).__name__} {f}")
    if len(stationen) < 2:
        raise RuntimeError("Zu wenig Wetterdaten. " + " | ".join(fehler))
    # Für vergangene Stunden melden viele Stationen keine Strahlung: Mittel der anderen, sonst der Nachbarstunden
    reihen = list(stationen.values())
    mittel = []
    for h in range(24):
        da = [r[h]["solar"] for r in reihen if r[h]["solar"] is not None]
        mittel.append(sum(da) / len(da) if da else None)
    for h in range(24):
        ersatz = mittel[h]
        if ersatz is None:
            nachbarn = [mittel[n] for n in (h - 1, h + 1) if 0 <= n < 24 and mittel[n] is not None]
            if not nachbarn and VON <= h <= 17:
                raise RuntimeError(f"Keine Strahlungsdaten um {h} Uhr")
            ersatz = sum(nachbarn) / len(nachbarn) if nachbarn else 0
        for r in reihen:
            if r[h]["solar"] is None:
                r[h]["solar"] = ersatz
    return reihen, fehler


def verbrauch(tag):
    """Verbrauchsprognose Deutschland in GW (SMARD), sonst gleicher Wochentag davor."""
    basis = "https://www.smard.de/app/chart_data/411/DE"
    wochen = sorted(hole(f"{basis}/index_hour.json")["timestamps"])
    dateien = {}
    for zurueck in (0, 7, 14):
        reihe = []
        for z in stunden(tag - timedelta(days=zurueck)):
            woche = max((w for w in wochen if w <= z * 1000), default=None)
            if woche is not None and woche not in dateien:
                try:
                    dateien[woche] = dict(map(tuple, hole(f"{basis}/411_DE_hour_{woche}.json")["series"]))
                except RuntimeError:
                    dateien[woche] = {}
            reihe.append(dateien.get(woche, {}).get(z * 1000))
        if all(w is not None for w in reihe) and all(25000 < w < 100000 for w in reihe):
            return [w / 1000 for w in reihe], zurueck
    raise RuntimeError("keine Verbrauchsdaten")


def deutscher_mix(tag):
    """Anteil erneuerbarer Energien an der Last in Deutschland je Stunde in Prozent.

    Energy-Charts (Fraunhofer ISE): zuerst die freien Datendateien der Stromampel, dann die API.
    """
    ordner = "https://www.energy-charts.info/charts/consumption_advice/data/de"

    def tagesdatei():
        reihen = hole(f"{ordner}/day_{tag:%Y_%m_%d}.json", (5, None))
        werte = {}
        for art in ("actual", "forecast"):       # die Prognose ergänzt die gemessenen Werte
            for reihe in reihen:
                if reihe.get("taskFlag") == art:
                    werte.update((z // 1000, a) for z, a in zip(reihen[0]["xAxisValues"], reihe["data"]) if a is not None)
        return werte

    def prognosedatei():
        reihe = hole(f"{ordner}/ren_share_prognosis.json", (5, None))[0]
        return {z // 1000: a for z, a in zip(reihe["xAxisValues"], reihe["data"]) if a is not None}

    def schnittstelle():
        d = hole("https://api.energy-charts.info/signal?country=de", (None,))
        return {z: a for z, a in zip(d["unix_seconds"], d["share"]) if a is not None}

    fehler = []
    for quelle in (tagesdatei, prognosedatei, schnittstelle):
        try:
            werte, reihe = quelle(), []
            for z in stunden(tag):
                stunde = [a for t, a in werte.items() if z <= t < z + 3600]
                if not stunde:
                    raise RuntimeError("Prognose für den Tag fehlt noch")
                reihe.append(min(100, max(0, sum(stunde) / len(stunde))))
            print("Deutscher Mix aus:", quelle.__name__, file=sys.stderr)
            return reihe
        except Exception as f:
            fehler.append(f"{quelle.__name__}: {f}")
    raise RuntimeError(" | ".join(fehler))


# ---------------------------------------------------------------- Rechenmodell

def einstrahlung(ghi, zeit, neigung, azimut):
    """Strahlung auf einer geneigten Fläche aus der Globalstrahlung (Erbs, isotrop)."""
    if ghi <= 0:
        return 0.0
    t = datetime.fromtimestamp(zeit, timezone.utc)
    n = t.timetuple().tm_yday
    b = 2 * math.pi * (n - 81) / 364
    zeitgleichung = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    dek = math.radians(23.45 * math.sin(2 * math.pi * (284 + n) / 365))
    w = math.radians(15 * (t.hour + t.minute / 60 + LON / 15 + zeitgleichung / 60 - 12))
    la, ne, az = math.radians(LAT), math.radians(neigung), math.radians(azimut)
    hoehe = max(math.sin(la) * math.sin(dek) + math.cos(la) * math.cos(dek) * math.cos(w), .03)
    k = min(ghi / (1361 * (1 + .033 * math.cos(2 * math.pi * n / 365)) * hoehe), 1)
    if k <= .22:
        diffus = 1 - .09 * k
    elif k <= .8:
        diffus = .9511 - .1604 * k + 4.388 * k**2 - 16.638 * k**3 + 12.336 * k**4
    else:
        diffus = .165
    einfall = (math.sin(dek) * math.sin(la) * math.cos(ne)
               - math.sin(dek) * math.cos(la) * math.sin(ne) * math.cos(az)
               + math.cos(dek) * math.cos(la) * math.cos(ne) * math.cos(w)
               + math.cos(dek) * math.sin(la) * math.sin(ne) * math.cos(az) * math.cos(w)
               + math.cos(dek) * math.sin(ne) * math.sin(az) * math.sin(w))
    direkt = (1 - diffus) * ghi * min(max(einfall, 0) / max(hoehe, .087), 6)
    return direkt + diffus * ghi * (1 + math.cos(ne)) / 2 + ghi * .1 * (1 - math.cos(ne))


def solarleistung(w, zeit, flaechen):
    """Leistung je installiertem Watt, mit Temperatureinfluss und Wechselrichtergrenze."""
    summe = 0
    for anteil, neigung, azimut in flaechen:
        g = einstrahlung(w["solar"], zeit, neigung, azimut)
        zelle = w["temp"] + .03 * g
        summe += anteil * min(g / 1000 * .88 * (1 - .004 * (zelle - 25)), .8)
    return summe * (SCHNEE_AUF_MODULEN if w["schnee"] else 1)


KENNLINIE = [(0, 0), (3, 0), (4, .03), (5, .08), (6, .15), (7, .25), (8, .39), (9, .55), (10, .72),
             (11, .86), (12, .94), (13, .98), (14, 1), (25, 1), (25.1, 0), (80, 0)]


def windleistung(v10, stunde):
    """Auslastung eines Windparks aus dem Wind in 10 m Höhe."""
    nabe = v10 * (NABENHOEHE / 10) ** (.17 if 9 <= stunde < 16 else .22)

    def kurve(v):
        for (a, x), (b, y) in zip(KENNLINIE, KENNLINIE[1:]):
            if a <= v <= b:
                return x + (y - x) * (v - a) / (b - a)
        return 0
    return .88 * sum(g * kurve(max(0, nabe + d)) for d, g in ((-2, .1), (-1, .2), (0, .4), (1, .2), (2, .1)))


def co2_deutschland(anteil):
    """CO2-Wert des deutschen Mix aus dem Ökostrom-Anteil (0 bis 1). Etwas fossiler Strom läuft immer mit."""
    fossil = max(1 - anteil, .1)
    return (1 - fossil) * CO2_OEKO_DE + fossil * CO2_REST_DE


def rechne(tag, stationen, last, mix):
    """Je Stunde: Erzeugung, Verbrauch, Deckung der Region, Ökostrom-Anteil und CO2-Wert."""
    tabelle = []
    for h, z in enumerate(stunden(tag)):
        mitte, n = z + 1800, len(stationen)
        solar = sum(SOLAR_FREI * solarleistung(s[h], mitte, FREIFLAECHE)
                    + SOLAR_DACH * solarleistung(s[h], mitte, DAECHER) for s in stationen) / n
        wind = sum(WIND * windleistung(s[h]["wind"], h) for s in stationen) / n
        bio = BIOGAS * BIOGAS_AUSLASTUNG
        bedarf = last[h] / SPITZE_DE * SPITZE_REGION
        deckung = (solar + wind + bio) / bedarf
        eigen = min(deckung, 1)
        oeko = 100 * eigen + (1 - eigen) * (mix[h] if mix else 50)
        co2 = (eigen * (solar * CO2_SOLAR + wind * CO2_WIND + bio * CO2_BIOGAS) / (solar + wind + bio)
               + (1 - eigen) * (co2_deutschland(mix[h] / 100) if mix else CO2_MIX_DE))
        tabelle.append(dict(stunde=h, solar=solar, wind=wind, biogas=bio, verbrauch=bedarf,
                            region=100 * deckung, oeko=oeko, co2=co2))
    return tabelle


def auswerten(tag, tabelle, mit_mix, hinweise):
    def mittel(h, n, feld):
        return sum(x[feld] for x in tabelle[h:h + n]) / n

    def gramm(wert):
        return 10 * round(wert / 10)
    start = max(range(VON, BIS), key=lambda h: (round(tabelle[h]["oeko"]), tabelle[h]["region"]))
    schlecht = min(range(VON, BIS), key=lambda h: (round(mittel(h, 3, "oeko")), mittel(h, 3, "region")))
    best = tabelle[start]
    gut = [x["stunde"] for x in tabelle[VON:] if x["oeko"] >= best["oeko"] - 5]
    a = b = start
    while a - 1 in gut:
        a -= 1
    while b + 1 in gut:
        b += 1
    erzeugt = best["solar"] + best["wind"] + best["biogas"]
    # Deckt die Region alles selbst, steht der Anteil auch ohne den deutschen Mix fest
    oeko = round(best["oeko"]) if mit_mix or best["region"] >= 100 else None
    co2 = gramm(best["co2"])
    if oeko is None:
        hinweise = hinweise + ["Der deutsche Strommix für diesen Tag fehlt noch, deshalb ist der CO₂-Wert gröber geschätzt."]
    zeilen = [f"Strom-Sweetspot heute: {start}–{start + 1} Uhr" + (f", rund {oeko} % Ökostrom" if oeko is not None else ""),
              f"CO₂ in dieser Stunde: rund {co2} g pro kWh",
              f"Auch gut: {a}–{b + 1} Uhr",
              f"Region im Sweetspot: {round(best['region'])} % des eigenen Verbrauchs (Wind {round(100 * best['wind'] / erzeugt)} %, "
              f"Sonne {round(100 * best['solar'] / erzeugt)} %, Biogas {round(100 * best['biogas'] / erzeugt)} %)"]
    lohnt = best["oeko"] - mittel(schlecht, 3, "oeko") >= 8
    if lohnt:
        zeilen.append(f"Meiden: {schlecht}–{schlecht + 3} Uhr" + (
            f", rund {round(mittel(schlecht, 3, 'oeko'))} % Ökostrom und {gramm(mittel(schlecht, 3, 'co2'))} g CO₂ pro kWh"
            if mit_mix else ""))
    else:
        zeilen.append("Der Unterschied zwischen den Stunden ist klein, Verschieben lohnt sich kaum.")
    return dict(datum=str(tag), start=start, ende=start + 1, oeko=oeko, co2=co2,
                region=round(best["region"]), gut_von=a, gut_bis=b + 1,
                meiden_von=schlecht if lohnt else None, meiden_bis=schlecht + 3 if lohnt else None,
                co2_meiden=gramm(mittel(schlecht, 3, "co2")) if lohnt and mit_mix else None,
                nachricht=zeilen + hinweise,
                stunden=[{k: round(v) for k, v in x.items()} for x in tabelle])


# ---------------------------------------------------------------- Kalender

def falte(zeile):
    """iCalendar-Zeilen dürfen höchstens 75 Byte lang sein."""
    aus, n = b"", 0
    for zeichen in zeile:
        b = zeichen.encode()
        if n + len(b) > 73:
            aus, n = aus + b"\r\n ", 1
        aus, n = aus + b, n + len(b)
    return aus.decode()


def termin(ergebnis, stand=None):
    def utc(stunde):
        t = datetime.fromisoformat(ergebnis["datum"]).replace(hour=stunde % 24, tzinfo=BERLIN) + timedelta(days=stunde // 24)
        return t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def text(s):
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    titel = f"Strom-Sweetspot: ca. {ergebnis['co2']} g CO₂/kWh" + (
        f", {ergebnis['oeko']} % Öko" if ergebnis["oeko"] is not None else "")
    zeilen = ["BEGIN:VEVENT", f"UID:strom-sweetspot-{ergebnis['datum']}@stromtipp",
              f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
              f"DTSTART:{utc(ergebnis['start'])}", f"DTEND:{utc(ergebnis['ende'])}",
              f"SUMMARY:{text(titel)}", f"DESCRIPTION:{text(chr(10).join(ergebnis['nachricht'][1:] + ([stand] if stand else [])))}",
              "TRANSP:TRANSPARENT",
              "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{text(titel)}",
              f"TRIGGER:-PT{(ergebnis['start'] - HINWEIS_UM) * 60}M", "END:VALARM", "END:VEVENT"]
    return "\r\n".join(map(falte, zeilen))


def schreibe_kalender(pfad, ergebnisse, tag, stand=None):
    """Ersetzt die Termine der berechneten Tage und behält die letzten Wochen."""
    alt = pfad.read_bytes().decode() if pfad.exists() else ""
    termine = {}
    for block in re.findall(r"BEGIN:VEVENT.*?END:VEVENT", alt, re.S):
        d = re.search(r"UID:strom-sweetspot-(\d{4}-\d\d-\d\d)@", block)
        if d and datetime.fromisoformat(d[1]).date() >= tag - timedelta(days=TAGE_IM_KALENDER):
            termine[d[1]] = block
    for ergebnis in ergebnisse:
        termine[ergebnis["datum"]] = termin(ergebnis, stand)
    kopf = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Stromtipp//DE", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
            "X-WR-CALNAME:Strom-Sweetspot", "X-WR-TIMEZONE:Europe/Berlin",
            "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    pfad.write_bytes("\r\n".join(kopf + [termine[k] for k in sorted(termine)] + ["END:VCALENDAR", ""]).encode())


def berechne(tag, punkte, mit_mix=True):
    """Sweetspot eines Tages aus Wetter, Verbrauch und deutschem Mix (für Vorschautage gibt es den Mix noch nicht)."""
    hinweise = []
    stationen, luecken = wetter(tag, punkte)
    for l in luecken:
        print(tag, "Wetterpunkt übersprungen:", l, file=sys.stderr)
    if any(s[h]["schnee"] for s in stationen for h in range(9, 16)):
        hinweise.append("Schnee auf den Solarmodulen ist grob eingerechnet.")
    try:
        last, zurueck = verbrauch(tag)
        if zurueck:
            print(f"{tag} Verbrauch von vor {zurueck} Tagen genommen", file=sys.stderr)
    except Exception as f:
        print(tag, "Verbrauch:", f, file=sys.stderr)
        last = [55] * 24
        hinweise.append("Der Verbrauch der Region ist nur geschätzt.")
    try:
        mix = deutscher_mix(tag) if mit_mix else None
    except Exception as f:
        print(tag, "Deutscher Mix:", f, file=sys.stderr)
        mix = None
    tabelle = rechne(tag, stationen, last, mix)
    return auswerten(tag, tabelle, mix is not None, hinweise), tabelle, len(stationen)


def main():
    jetzt = datetime.now(BERLIN)
    if len(sys.argv) > 1:
        tag = date.fromisoformat(sys.argv[1])
    else:
        tag = jetzt.date() + timedelta(days=1 if jetzt.hour >= 18 else 0)   # abends schon für morgen
    punkte, fehler = lade_wetter(tag)
    for f in fehler:
        print("Wetterpunkt nicht geladen:", f, file=sys.stderr)
    ergebnis, tabelle, anzahl = berechne(tag, punkte)
    ergebnis["stand"] = jetzt.isoformat(timespec="minutes")
    ergebnis["wetterstationen"] = anzahl
    (ORDNER / "heute.json").write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    schreibe_kalender(ORDNER / "strom.ics", [ergebnis], tag)
    for x in tabelle:
        print("{stunde:02d} Uhr  Solar {solar:5.0f}  Wind {wind:4.0f}  Biogas {biogas:4.0f}  Verbrauch {verbrauch:4.0f}  "
              "Region {region:4.0f} %  Öko {oeko:3.0f} %  CO2 {co2:3.0f} g".format(**x))
    print("\n" + "\n".join(ergebnis["nachricht"]))

    # Vorschau für Google Kalender. Fehlt ein späterer Tag, bleibt der Rest trotzdem gültig.
    mehrere = [ergebnis]
    for n in range(1, VORSCHAU_TAGE + 1):
        try:
            mehrere.append(berechne(tag + timedelta(days=n), punkte, mit_mix=False)[0])
        except Exception as f:
            print(tag + timedelta(days=n), "keine Vorschau:", f, file=sys.stderr)
    schreibe_kalender(ORDNER / "google.ics", mehrere, tag, f"Vorhersage vom {jetzt.day}.{jetzt.month}., {jetzt:%H:%M} Uhr")
    print("\nVorschau:", ", ".join(f"{e['datum']} {e['start']}–{e['ende']} Uhr ({e['co2']} g)" for e in mehrere))


if __name__ == "__main__":
    main()
