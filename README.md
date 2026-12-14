# myStrom Switch Integration for Home Assistant

Eine Integration für myStrom WiFi-Schaltsteckdosen mit voller Unterstützung für das Home Assistant Energy Monitoring.

## Features

- ✅ Schalten der myStrom WiFi-Steckdosen
- ✅ Echtzeit-Leistungsmessung (Watt)
- ✅ Energieverbrauch-Tracking (kWh)
- ✅ Temperaturüberwachung
- ✅ Integration mit Home Assistant Energy Dashboard
- ✅ Auto-Discovery Unterstützung
- ✅ Manuelle Konfiguration per IP-Adresse
- ✅ Lokale Kommunikation (kein Cloud-Dienst erforderlich)

## Unterstützte Geräte

- myStrom WiFi Switch (CH)
- myStrom WiFi Switch EU

## Installation

### Home Assistant Marketplace (Empfohlen, ab Home Assistant 2026.11)

[![Repository im Home Assistant Marketplace öffnen.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=proBieri&repository=HAmyStrom&category=integration)

1. Klicken Sie auf den Button oben, oder öffnen Sie **Einstellungen** → **Marketplace** und fügen Sie das Repository `https://github.com/proBieri/HAmyStrom` als Integration hinzu (dafür ist eine GitHub-Verbindung nötig)
2. Installieren Sie **myStrom Switch**
3. Starten Sie Home Assistant neu

<!-- ha-marketplace:exclude-start -->
### HACS (Home Assistant vor 2026.11)

1. Öffnen Sie HACS in Ihrer Home Assistant Installation
2. Klicken Sie auf die drei Punkte oben rechts und wählen Sie "Custom repositories"
3. Fügen Sie die Repository-URL hinzu: `https://github.com/proBieri/HAmyStrom`
4. Wählen Sie die Kategorie "Integration" und klicken Sie auf "Hinzufügen"
5. Suchen Sie nach "myStrom Switch" und klicken Sie auf "Herunterladen"
6. Starten Sie Home Assistant neu

### Manuelle Installation

1. Laden Sie den neuesten Release herunter
2. Kopieren Sie den Ordner `custom_components/mystrom_switch` in Ihr Home Assistant `config/custom_components/` Verzeichnis
3. Starten Sie Home Assistant neu
<!-- ha-marketplace:exclude-end -->

## Konfiguration

### UI Konfiguration (Empfohlen)

1. Gehen Sie zu **Einstellungen** → **Geräte & Dienste**
2. Klicken Sie auf **+ Integration hinzufügen**
3. Suchen Sie nach **myStrom Switch**
4. Geben Sie die IP-Adresse Ihrer myStrom-Steckdose ein
5. Fertig!

### Auto-Discovery

Die Integration unterstützt automatische Erkennung von myStrom-Geräten im Netzwerk. Neu erkannte Geräte erscheinen automatisch in den Benachrichtigungen.

## Verwendung

### Entities

Nach der Einrichtung werden folgende Entities erstellt:

#### Switch
- `switch.mystrom_switch_xxx` - Hauptschalter zum Ein-/Ausschalten der Steckdose

#### Sensoren
- `sensor.mystrom_switch_xxx_power` - Aktuelle Leistungsaufnahme in Watt
- `sensor.mystrom_switch_xxx_energy` - Kumulierter Energieverbrauch in kWh
- `sensor.mystrom_switch_xxx_temperature` - Gerätetemperatur in °C

### Energy Dashboard Integration

1. Gehen Sie zu **Einstellungen** → **Dashboards** → **Energie**
2. Klicken Sie auf **Verbrauch hinzufügen**
3. Wählen Sie den Energy Sensor Ihrer myStrom-Steckdose
4. Optional: Ordnen Sie das Gerät einem Raum oder Gerät zu

Der Energieverbrauch wird nun automatisch im Energy Dashboard erfasst und visualisiert.

### Automatisierungsbeispiel

```yaml
automation:
  - alias: "Kaffeemaschine ausschalten nach 2 Stunden"
    trigger:
      - platform: state
        entity_id: switch.mystrom_switch_kaffeemaschine
        to: "on"
        for:
          hours: 2
    action:
      - service: switch.turn_off
        target:
          entity_id: switch.mystrom_switch_kaffeemaschine
      - service: notify.mobile_app
        data:
          message: "Kaffeemaschine wurde automatisch ausgeschaltet"

  - alias: "Benachrichtigung bei hohem Energieverbrauch"
    trigger:
      - platform: numeric_state
        entity_id: sensor.mystrom_switch_heizung_power
        above: 1500
    action:
      - service: notify.mobile_app
        data:
          message: "Achtung: Hoher Energieverbrauch bei {{ trigger.to_state.attributes.friendly_name }}: {{ trigger.to_state.state }} W"
```

## API Endpunkte

Die Integration nutzt die lokale REST API der myStrom-Geräte:

- `GET /report` - Status und Messwerte abrufen
- `GET /relay?state=1` - Einschalten
- `GET /relay?state=0` - Ausschalten
- `GET /toggle` - Umschalten
- `GET /info` - Geräteinformationen

## Troubleshooting

### Gerät wird nicht gefunden
- Stellen Sie sicher, dass das Gerät mit dem gleichen Netzwerk verbunden ist
- Überprüfen Sie die IP-Adresse des Geräts (z.B. in der myStrom App oder im Router)
- Stellen Sie sicher, dass keine Firewall die Kommunikation blockiert

### Sensoren zeigen keine Werte
- Überprüfen Sie, ob das Gerät erreichbar ist
- Prüfen Sie die Home Assistant Logs unter **Einstellungen** → **System** → **Protokolle**
- Das Update-Intervall beträgt 30 Sekunden

### Energy Sensor zeigt falsche Werte
Der Energy Sensor berechnet den Verbrauch basierend auf den Leistungsmessungen. Die Genauigkeit hängt vom Update-Intervall ab. Für genaueste Messungen sollte das Gerät kontinuierlich erreichbar sein.

<!-- ha-marketplace:exclude-start -->
## Entwicklung

### Voraussetzungen
- Home Assistant Core >= 2025.2.0
- Python >= 3.13

### Lokale Entwicklung

```bash
# Repository klonen
git clone https://github.com/proBieri/HAmyStrom.git
cd HAmyStrom

# In Home Assistant custom_components Ordner verlinken
ln -s $(pwd)/custom_components/mystrom_switch /path/to/homeassistant/config/custom_components/

# Home Assistant neu starten
```
<!-- ha-marketplace:exclude-end -->

## Lizenz

MIT License - siehe [LICENSE](LICENSE) Datei für Details

## Credits

Entwickelt für die Home Assistant Community

## Support

Bei Problemen oder Fragen erstellen Sie bitte ein [Issue auf GitHub](https://github.com/proBieri/HAmyStrom/issues).
