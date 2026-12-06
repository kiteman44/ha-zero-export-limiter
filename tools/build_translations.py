"""Generate strings.json and translations/{en,fr,de}.json from one table.

Keeping every language in one place guarantees identical keys.
Run: python tools/build_translations.py
"""

from __future__ import annotations

import json
from pathlib import Path

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "zero_export_limiter"
LANGS = ("en", "fr", "de")


def T(en: str, fr: str, de: str) -> dict[str, str]:
    return {"en": en, "fr": fr, "de": de}


# ---------------------------------------------------------------- fields
FIELDS = {
    "grid_mode": (
        T("Grid measurement", "Mesure du réseau", "Netzmessung"),
        T(
            "Signed sensors (+ import, − export), or separate import and export sensors.",
            "Capteurs signés (+ achat, − injection), ou capteurs d'achat et d'injection séparés.",
            "Vorzeichenbehaftete Sensoren (+ Bezug, − Einspeisung) oder getrennte Bezugs- und Einspeisesensoren.",
        ),
    ),
    "invert": (
        T("Invert sign", "Inverser le signe", "Vorzeichen umkehren"),
        T(
            "Enable if your meter reports export as positive.",
            "À cocher si votre compteur compte l'injection en positif.",
            "Aktivieren, wenn Ihr Zähler die Einspeisung positiv meldet.",
        ),
    ),
    "grid_sensors": (
        T("Grid power sensor(s)", "Capteur(s) de puissance réseau", "Netzleistungssensor(en)"),
        T(
            "One sensor, or one per phase: their sum is regulated.",
            "Un capteur, ou un par phase : c'est leur somme qui est régulée.",
            "Ein Sensor oder einer pro Phase: geregelt wird die Summe.",
        ),
    ),
    "import_sensors": (
        T("Import power sensor(s)", "Capteur(s) de puissance achetée", "Bezugsleistungssensor(en)"),
        T("Positive values, summed.", "Valeurs positives, additionnées.", "Positive Werte, summiert."),
    ),
    "export_sensors": (
        T("Export power sensor(s)", "Capteur(s) de puissance injectée", "Einspeiseleistungssensor(en)"),
        T("Positive values, summed.", "Valeurs positives, additionnées.", "Positive Werte, summiert."),
    ),
    "margin": (
        T("Target margin", "Marge cible", "Zielreserve"),
        T(
            "Grid import aimed at in steady state.",
            "Achat visé en régime établi.",
            "Angestrebter Netzbezug im eingeschwungenen Zustand.",
        ),
    ),
    "jump": (
        T("Change trigger", "Seuil de variation", "Änderungsschwelle"),
        T(
            "A new grid value triggers an evaluation if it differs at least this much from the previous one.",
            "Une nouvelle valeur réseau déclenche un calcul si elle diffère au moins de ceci de la précédente.",
            "Ein neuer Netzwert löst eine Berechnung aus, wenn er mindestens so stark vom vorherigen abweicht.",
        ),
    ),
    "period": (
        T("Evaluation period", "Période d'évaluation", "Auswertungsintervall"),
        T("Periodic check interval.", "Intervalle de vérification périodique.", "Intervall der periodischen Prüfung."),
    ),
    "periodic_deviation": (
        T("Periodic deviation", "Écart périodique", "Periodische Abweichung"),
        T(
            "The periodic check acts when |grid − margin| reaches this value.",
            "La vérification périodique agit quand |réseau − marge| atteint cette valeur.",
            "Die periodische Prüfung greift, wenn |Netz − Reserve| diesen Wert erreicht.",
        ),
    ),
    "forced_interval": (
        T("Forced evaluation", "Évaluation forcée", "Erzwungene Auswertung"),
        T(
            "Evaluate at least this often while inverters produce.",
            "Évaluer au moins à cette fréquence tant que les onduleurs produisent.",
            "Mindestens so oft auswerten, solange die Wechselrichter produzieren.",
        ),
    ),
    "initial_delay": (
        T("Initial delay", "Délai initial", "Anfangsverzögerung"),
        T(
            "Wait before acting, to let measurements settle.",
            "Attente avant d'agir, pour laisser les mesures se stabiliser.",
            "Wartezeit vor dem Eingreifen, damit sich die Messwerte stabilisieren.",
        ),
    ),
    "immediate_export": (
        T("Immediate reaction above export of", "Réaction immédiate si injection supérieure à", "Sofortige Reaktion ab Einspeisung von"),
        T("No initial delay above this export.", "Pas de délai initial au-delà de cette injection.", "Keine Anfangsverzögerung oberhalb dieser Einspeisung."),
    ),
    "immediate_import": (
        T("Immediate reaction above import of", "Réaction immédiate si achat supérieur à", "Sofortige Reaktion ab Bezug von"),
        T("No initial delay above this import.", "Pas de délai initial au-delà de cet achat.", "Keine Anfangsverzögerung oberhalb dieses Bezugs."),
    ),
    "confirm_delay": (
        T("Import confirmation", "Confirmation d'achat", "Bezugsbestätigung"),
        T(
            "Before raising, the smallest import over this window is used (short loads are ignored).",
            "Avant une hausse, on retient le plus petit achat sur cette durée (les charges brèves sont ignorées).",
            "Vor einer Erhöhung wird der kleinste Bezug in diesem Fenster verwendet (kurze Lasten werden ignoriert).",
        ),
    ),
    "settle_time": (
        T("Settling time", "Temps de stabilisation", "Einschwingzeit"),
        T(
            "No raise is sent to an inverter this soon after its last command.",
            "Aucune hausse n'est envoyée à un onduleur moins de ce délai après sa dernière commande.",
            "Keine Erhöhung an einen Wechselrichter so kurz nach seinem letzten Befehl.",
        ),
    ),
    "max_commands": (
        T("Max commands per minute and inverter", "Commandes max par minute et par onduleur", "Max. Befehle pro Minute und Wechselrichter"),
        T("Runaway protection (6 recommended).", "Anti-emballement (6 recommandé).", "Schutz vor Aufschaukeln (6 empfohlen)."),
    ),
    "stale_timeout": (
        T("Grid sensor lost after", "Capteur réseau perdu après", "Netzsensor verloren nach"),
        T(
            "Without a new report for this long, the grid sensor is considered unavailable.",
            "Sans nouvelle valeur pendant cette durée, le capteur réseau est considéré indisponible.",
            "Ohne neuen Wert in dieser Zeit gilt der Netzsensor als nicht verfügbar.",
        ),
    ),
    "failsafe_action": (
        T("If the grid sensor is lost", "Si le capteur réseau est perdu", "Bei Verlust des Netzsensors"),
        T(
            "Limits are frozen until the delay above, then this action is applied.",
            "Les limites sont gelées jusqu'au délai ci-dessus, puis cette action est appliquée.",
            "Die Limits werden bis zur obigen Zeit eingefroren, danach wird diese Aktion ausgeführt.",
        ),
    ),
    "fallback_percent": (
        T("Fallback limit", "Limite de repli", "Rückfall-Limit"),
        T(
            "Percentage of each inverter's maximum, never below its minimum limit.",
            "Pourcentage du max de chaque onduleur, jamais sous sa limite min.",
            "Prozent der Maximalleistung jedes Wechselrichters, nie unter seinem Minimal-Limit.",
        ),
    ),
    "stop_action": (
        T("When the integration stops", "À l'arrêt de l'intégration", "Beim Stoppen der Integration"),
        T(
            "Applied when Home Assistant stops, the regulation is switched off or observation mode is selected.",
            "Appliqué à l'arrêt de Home Assistant, à la coupure de la régulation ou au passage en observation.",
            "Wird beim Beenden von Home Assistant, beim Ausschalten der Regelung oder beim Wechsel in den Beobachtungsmodus angewendet.",
        ),
    ),
    "start_mode": (
        T("Initial mode", "Mode initial", "Anfangsmodus"),
        T(
            "Observation computes and logs without sending anything.",
            "L'observation calcule et journalise sans rien envoyer.",
            "Im Beobachtungsmodus wird berechnet und protokolliert, aber nichts gesendet.",
        ),
    ),
    "eta_default": (
        T("Default efficiency", "Rendement par défaut", "Standard-Wirkungsgrad"),
        T("Used when DC power is too low or unknown.", "Utilisé si la puissance DC est trop faible ou inconnue.", "Wird verwendet, wenn die DC-Leistung zu gering oder unbekannt ist."),
    ),
    "eta_min": (
        T("Minimum efficiency", "Rendement minimal", "Minimaler Wirkungsgrad"),
        T("Lower bound of the AC/DC estimate.", "Borne basse de l'estimation AC/DC.", "Untergrenze der AC/DC-Schätzung."),
    ),
    "eta_max": (
        T("Maximum efficiency", "Rendement maximal", "Maximaler Wirkungsgrad"),
        T("Upper bound of the AC/DC estimate.", "Borne haute de l'estimation AC/DC.", "Obergrenze der AC/DC-Schätzung."),
    ),
    "dc_min": (
        T("Minimum DC power for the estimate", "Puissance DC minimale pour l'estimation", "Minimale DC-Leistung für die Schätzung"),
        T("Below it the default efficiency is used.", "En dessous, le rendement par défaut est utilisé.", "Darunter wird der Standard-Wirkungsgrad verwendet."),
    ),
    # inverter
    "name": (T("Name", "Nom", "Name"), None),
    "limit_entity": (
        T("Non-persistent limit (W)", "Limite non persistante (W)", "Nicht persistentes Limit (W)"),
        T(
            "Number entity setting the NON-PERSISTENT power limit in watts. Never use a persistent limit: it wears the inverter's flash memory.",
            "Entité number qui fixe la limite NON PERSISTANTE en watts. N'utilisez jamais une limite persistante : elle use la mémoire flash de l'onduleur.",
            "Number-Entität für das NICHT PERSISTENTE Leistungslimit in Watt. Niemals ein persistentes Limit verwenden: es verschleißt den Flash-Speicher des Wechselrichters.",
        ),
    ),
    "max_power": (
        T("Maximum power", "Puissance max", "Maximalleistung"),
        T("Rated AC power of the inverter.", "Puissance AC nominale de l'onduleur.", "AC-Nennleistung des Wechselrichters."),
    ),
    "min_limit": (
        T("Minimum limit", "Limite min", "Minimales Limit"),
        T("Leave empty for 3 % of the maximum.", "Laisser vide pour 3 % du max.", "Leer lassen für 3 % des Maximums."),
    ),
    "inputs": (
        T("Number of MPPT inputs", "Nombre d'entrées MPPT", "Anzahl MPPT-Eingänge"),
        T("The limit is split equally between them.", "La limite est répartie à parts égales entre elles.", "Das Limit wird gleichmäßig auf sie verteilt."),
    ),
    "ac_sensor": (T("AC power", "Puissance AC", "AC-Leistung"), None),
    "input_sensors": (
        T("Power per input (optional)", "Puissance par entrée (optionnel)", "Leistung pro Eingang (optional)"),
        T(
            "One DC sensor per input, in order. Without them the AC power is split equally.",
            "Un capteur DC par entrée, dans l'ordre. Sans eux, la puissance AC est répartie à parts égales.",
            "Ein DC-Sensor pro Eingang, in Reihenfolge. Ohne sie wird die AC-Leistung gleichmäßig aufgeteilt.",
        ),
    ),
    "dc_sensor": (
        T("Total DC power (optional)", "Puissance DC totale (optionnel)", "Gesamte DC-Leistung (optional)"),
        T("Used to estimate the efficiency.", "Sert à estimer le rendement.", "Dient zur Schätzung des Wirkungsgrads."),
    ),
    "reachable_sensor": (
        T("Reachable (optional)", "Joignable (optionnel)", "Erreichbar (optional)"),
        T("Without it, the availability of the limit entity is used.", "Sinon, la disponibilité de l'entité limite est utilisée.", "Ohne ihn wird die Verfügbarkeit der Limit-Entität verwendet."),
    ),
    "producing_sensor": (
        T("Producing (optional)", "Produit (optionnel)", "Produziert (optional)"),
        T("Without it, AC power above 5 W.", "Sinon, puissance AC supérieure à 5 W.", "Ohne ihn: AC-Leistung über 5 W."),
    ),
    "down_threshold": (
        T("Minimum decrease", "Baisse minimale", "Minimale Absenkung"),
        T("Default 8 W (10 W without per-input sensors).", "Défaut 8 W (10 W sans capteurs par entrée).", "Standard 8 W (10 W ohne Sensoren pro Eingang)."),
    ),
    "up_threshold": (
        T("Minimum increase", "Hausse minimale", "Minimale Erhöhung"),
        T("Default 20 W (10 W without per-input sensors).", "Défaut 20 W (10 W sans capteurs par entrée).", "Standard 20 W (10 W ohne Sensoren pro Eingang)."),
    ),
    "saturation_abs": (
        T("Saturation margin (W)", "Marge de saturation (W)", "Sättigungsreserve (W)"),
        T("Default 8 W (15 W without per-input sensors).", "Défaut 8 W (15 W sans capteurs par entrée).", "Standard 8 W (15 W ohne Sensoren pro Eingang)."),
    ),
    "saturation_rel": (
        T("Saturation margin (%)", "Marge de saturation (%)", "Sättigungsreserve (%)"),
        T(
            "A panel is saturated when it produces at least ceiling − max(W, % × ceiling). Default 10 % (12 % without per-input sensors).",
            "Un panneau est saturé s'il produit au moins plafond − max(W ; % × plafond). Défaut 10 % (12 % sans capteurs par entrée).",
            "Ein Modul ist gesättigt, wenn es mindestens Obergrenze − max(W; % × Obergrenze) liefert. Standard 10 % (12 % ohne Sensoren pro Eingang).",
        ),
    ),
}


def fields(*names: str) -> tuple[dict, dict]:
    data = {lang: {} for lang in LANGS}
    desc = {lang: {} for lang in LANGS}
    for n in names:
        label, help_ = FIELDS[n]
        for lang in LANGS:
            data[lang][n] = label[lang]
            if help_:
                desc[lang][n] = help_[lang]
    return data, desc


def step(title: T, description: T | None, names: tuple[str, ...] = (), sections=None):
    out = {lang: {"title": title[lang]} for lang in LANGS}
    if description:
        for lang in LANGS:
            out[lang]["description"] = description[lang]
    if names:
        data, desc = fields(*names)
        for lang in LANGS:
            out[lang]["data"] = data[lang]
            out[lang]["data_description"] = desc[lang]
    if sections:
        for lang in LANGS:
            out[lang]["sections"] = {}
        for sec, (name, sec_desc, sec_fields) in sections.items():
            data, desc = fields(*sec_fields)
            for lang in LANGS:
                out[lang]["sections"][sec] = {
                    "name": name[lang],
                    "data": data[lang],
                    "data_description": desc[lang],
                }
                if sec_desc:
                    out[lang]["sections"][sec]["description"] = sec_desc[lang]
    return out


SETTINGS_SECTIONS = {
    "regulation": (
        T("Regulation", "Régulation", "Regelung"),
        None,
        ("margin", "jump", "period", "periodic_deviation", "forced_interval",
         "initial_delay", "immediate_export", "immediate_import", "confirm_delay",
         "settle_time"),
    ),
    "safety": (
        T("Safety", "Sécurité", "Sicherheit"),
        None,
        ("max_commands", "stale_timeout", "failsafe_action", "fallback_percent",
         "stop_action", "start_mode"),
    ),
    "advanced": (
        T("Advanced: efficiency", "Avancé : rendement", "Erweitert: Wirkungsgrad"),
        None,
        ("eta_default", "eta_min", "eta_max", "dc_min"),
    ),
}

STEP_MODE = step(
    T("Grid measurement", "Mesure du réseau", "Netzmessung"),
    T(
        "How is the power at your grid connection measured? Any meter works (single or three phase).",
        "Comment la puissance au point de raccordement est-elle mesurée ? Tout compteur convient (mono ou triphasé).",
        "Wie wird die Leistung am Netzanschluss gemessen? Jeder Zähler funktioniert (ein- oder dreiphasig).",
    ),
    ("grid_mode", "invert"),
)
STEP_GRID = step(
    T("Grid sensors", "Capteurs réseau", "Netzsensoren"),
    None,
    ("grid_sensors", "import_sensors", "export_sensors"),
)
STEP_SETTINGS = step(
    T("Settings", "Réglages", "Einstellungen"),
    T(
        "Defaults are suited to most installations. Add your inverters afterwards with « Add inverter ».",
        "Les valeurs par défaut conviennent à la plupart des installations. Ajoutez ensuite vos onduleurs avec « Ajouter un onduleur ».",
        "Die Standardwerte passen für die meisten Anlagen. Fügen Sie danach Ihre Wechselrichter mit « Wechselrichter hinzufügen » hinzu.",
    ),
    sections=SETTINGS_SECTIONS,
)
INVERTER_SECTIONS = {
    "thresholds": (
        T("Thresholds (optional)", "Seuils (optionnel)", "Schwellen (optional)"),
        T("Leave empty for the defaults.", "Laisser vide pour les valeurs par défaut.", "Leer lassen für Standardwerte."),
        ("down_threshold", "up_threshold", "saturation_abs", "saturation_rel"),
    )
}
INVERTER_FIELDS = ("name", "limit_entity", "max_power", "min_limit", "inputs", "ac_sensor",
                   "input_sensors", "dc_sensor", "reachable_sensor", "producing_sensor")
INVERTER_DESC = T(
    "Check that the limit entity is NON-PERSISTENT (e.g. « limit_nonpersistent_absolute » on OpenDTU).",
    "Vérifiez que l'entité limite est NON PERSISTANTE (par ex. « limit_nonpersistent_absolute » sur OpenDTU).",
    "Prüfen Sie, dass die Limit-Entität NICHT PERSISTENT ist (z. B. « limit_nonpersistent_absolute » bei OpenDTU).",
)
STEP_INVERTER = step(T("Inverter", "Onduleur", "Wechselrichter"), INVERTER_DESC, INVERTER_FIELDS, INVERTER_SECTIONS)

ERRORS_MAIN = {
    "sensor_required": T("Select at least one sensor.", "Sélectionnez au moins un capteur.", "Mindestens einen Sensor auswählen."),
    "not_power_unit": T("The sensor must be in W or kW.", "Le capteur doit être en W ou kW.", "Der Sensor muss in W oder kW messen."),
    "eta_bounds": T("Minimum efficiency must not exceed maximum.", "Le rendement min ne doit pas dépasser le max.", "Der minimale Wirkungsgrad darf den maximalen nicht übersteigen."),
}
ERRORS_INVERTER = {
    "persistent_limit": T(
        "This looks like a PERSISTENT limit: refused to protect the inverter's flash memory.",
        "Ceci ressemble à une limite PERSISTANTE : refusée pour protéger la mémoire flash de l'onduleur.",
        "Das sieht nach einem PERSISTENTEN Limit aus: abgelehnt, um den Flash-Speicher zu schützen.",
    ),
    "percent_limit": T("Limits in % are not supported yet: choose the absolute limit in W.", "Les limites en % ne sont pas encore prises en charge : choisissez la limite absolue en W.", "Limits in % werden noch nicht unterstützt: absolutes Limit in W wählen."),
    "limit_unit": T("The limit entity must be in W.", "L'entité limite doit être en W.", "Die Limit-Entität muss in W sein."),
    "limit_already_used": T("This limit entity is already used by another inverter.", "Cette entité limite est déjà utilisée par un autre onduleur.", "Diese Limit-Entität wird bereits von einem anderen Wechselrichter verwendet."),
    "min_max": T("The minimum limit must be below the maximum power.", "La limite min doit être inférieure à la puissance max.", "Das minimale Limit muss unter der Maximalleistung liegen."),
    "inputs_mismatch": T("Select exactly one sensor per MPPT input.", "Sélectionnez exactement un capteur par entrée MPPT.", "Genau einen Sensor pro MPPT-Eingang auswählen."),
}

SELECTORS = {
    "grid_mode": {
        "net": T("Signed sensor(s): + import, − export", "Capteur(s) signé(s) : + achat, − injection", "Vorzeichenbehaftete(r) Sensor(en): + Bezug, − Einspeisung"),
        "split": T("Separate import and export sensors", "Capteurs d'achat et d'injection séparés", "Getrennte Bezugs- und Einspeisesensoren"),
    },
    "failsafe_action": {
        "fallback": T("Lower to the fallback limit", "Descendre à la limite de repli", "Auf Rückfall-Limit absenken"),
        "freeze": T("Keep limits as they are", "Laisser les limites telles quelles", "Limits unverändert lassen"),
        "max": T("Set limits to maximum", "Remettre les limites au max", "Limits auf Maximum setzen"),
    },
    "stop_action": {
        "max": T("Set limits to maximum", "Remettre les limites au max", "Limits auf Maximum setzen"),
        "keep": T("Keep limits as they are", "Laisser les limites telles quelles", "Limits unverändert lassen"),
    },
    "start_mode": {
        "observation": T("Observation", "Observation", "Beobachtung"),
        "active": T("Active", "Actif", "Aktiv"),
    },
}

STATUS = {
    "regulating": T("Regulating", "Régulation", "Regelt"),
    "observing": T("Observing", "Observation", "Beobachtet"),
    "idle": T("Idle", "En veille", "Leerlauf"),
    "grid_unavailable": T("Grid measurement unavailable", "Mesure réseau indisponible", "Netzmessung nicht verfügbar"),
    "disabled": T("Disabled", "Désactivée", "Deaktiviert"),
    "rate_limited": T("Rate limited", "Limitée (anti-emballement)", "Befehlsrate begrenzt"),
}

ENTITIES = {
    "sensor": {
        "status": T("Status", "État", "Status"),
        "grid_power": T("Grid power", "Puissance réseau", "Netzleistung"),
        "production": T("Production", "Production", "Erzeugung"),
        "limit_reserve": T("Limit reserve", "Réserve de limite", "Limit-Reserve"),
        "surplus": T("Available surplus (minimum)", "Surplus disponible (minimal)", "Verfügbarer Überschuss (minimal)"),
        "panel_ceiling": T("Panel ceiling", "Plafond par panneau", "Modul-Obergrenze"),
        "last_decision": T("Last decision", "Dernière décision", "Letzte Entscheidung"),
        "commands_today": T("Commands today", "Commandes aujourd'hui", "Befehle heute"),
        "energy_exported_today": T("Energy exported today", "Énergie injectée aujourd'hui", "Heute eingespeiste Energie"),
        "computed_limit": T("Computed limit", "Limite calculée", "Berechnetes Limit"),
        "tracked_limit": T("Tracked limit", "Limite suivie", "Verfolgtes Limit"),
        "saturated_panels": T("Saturated panels", "Panneaux saturés", "Gesättigte Module"),
        "efficiency": T("Estimated efficiency", "Rendement estimé", "Geschätzter Wirkungsgrad"),
        "last_command": T("Last command", "Dernière commande", "Letzter Befehl"),
        "commands_last_hour": T("Commands last hour", "Commandes dernière heure", "Befehle letzte Stunde"),
    },
    "binary_sensor": {
        "throttled": T("Throttling", "Bridage actif", "Drosselung aktiv"),
        "active": T("Regulated", "Pris en compte", "Geregelt"),
        "oscillating": T("Oscillating", "Oscillation", "Schwingt"),
    },
    "select": {"mode": T("Mode", "Mode", "Modus")},
    "switch": {"regulation": T("Regulation", "Régulation", "Regelung")},
    "button": {"reset_limits": T("Set limits to maximum", "Remettre les limites au max", "Limits auf Maximum setzen")},
}

ISSUES = {
    "persistent_limit": (
        T("Persistent limit detected", "Limite persistante détectée", "Persistentes Limit erkannt"),
        T(
            "Inverter {inverter} uses {entity}, which looks like a persistent limit. It is ignored to protect its flash memory. Reconfigure it with the non-persistent limit.",
            "L'onduleur {inverter} utilise {entity}, qui ressemble à une limite persistante. Il est ignoré pour protéger sa mémoire flash. Reconfigurez-le avec la limite non persistante.",
            "Wechselrichter {inverter} verwendet {entity}, das nach einem persistenten Limit aussieht. Er wird ignoriert, um seinen Flash-Speicher zu schützen. Bitte mit dem nicht persistenten Limit neu konfigurieren.",
        ),
    ),
    "grid_unavailable": (
        T("Grid measurement lost", "Mesure réseau perdue", "Netzmessung verloren"),
        T(
            "The grid power sensor has not reported for more than 10 minutes. The configured safety action has been applied.",
            "Le capteur de puissance réseau n'a rien remonté depuis plus de 10 minutes. L'action de sécurité configurée a été appliquée.",
            "Der Netzleistungssensor hat seit mehr als 10 Minuten keinen Wert gemeldet. Die konfigurierte Sicherheitsaktion wurde ausgeführt.",
        ),
    ),
}

EXCEPTIONS = {
    "observation_mode": T(
        "Not available in observation mode.",
        "Indisponible en mode observation.",
        "Im Beobachtungsmodus nicht verfügbar.",
    ),
}


def build(lang: str) -> dict:
    errors_main = {k: v[lang] for k, v in ERRORS_MAIN.items()}
    errors_inv = {k: v[lang] for k, v in ERRORS_INVERTER.items()}
    out = {
        "config": {
            "step": {
                "user": STEP_MODE[lang],
                "grid": STEP_GRID[lang],
                "settings": STEP_SETTINGS[lang],
            },
            "error": errors_main,
            "abort": {
                "already_configured": T("Already configured.", "Déjà configuré.", "Bereits eingerichtet.")[lang],
                "single_instance_allowed": T("Already configured.", "Déjà configuré.", "Bereits eingerichtet.")[lang],
            },
        },
        "options": {
            "step": {
                "init": STEP_MODE[lang],
                "grid": STEP_GRID[lang],
                "settings": STEP_SETTINGS[lang],
            },
            "error": errors_main,
        },
        "config_subentries": {
            "inverter": {
                "initiate_flow": {"user": T("Add inverter", "Ajouter un onduleur", "Wechselrichter hinzufügen")[lang]},
                "entry_type": T("Inverter", "Onduleur", "Wechselrichter")[lang],
                "step": {"user": STEP_INVERTER[lang], "reconfigure": STEP_INVERTER[lang]},
                "error": errors_inv,
                "abort": {
                    "reconfigure_successful": T("Inverter updated.", "Onduleur mis à jour.", "Wechselrichter aktualisiert.")[lang]
                },
            }
        },
        "selector": {
            key: {"options": {o: t[lang] for o, t in opts.items()}}
            for key, opts in SELECTORS.items()
        },
        "entity": {
            platform: {
                key: {"name": t[lang]} for key, t in names.items()
            }
            for platform, names in ENTITIES.items()
        },
        "issues": {
            key: {"title": title[lang], "description": desc[lang]}
            for key, (title, desc) in ISSUES.items()
        },
        "exceptions": {key: {"message": t[lang]} for key, t in EXCEPTIONS.items()},
    }
    out["entity"]["sensor"]["status"]["state"] = {k: v[lang] for k, v in STATUS.items()}
    out["entity"]["select"]["mode"]["state"] = {
        k: v[lang] for k, v in SELECTORS["start_mode"].items()
    }
    return out


def main() -> None:
    (COMPONENT / "translations").mkdir(exist_ok=True)
    for lang in LANGS:
        text = json.dumps(build(lang), ensure_ascii=False, indent=2) + "\n"
        (COMPONENT / "translations" / f"{lang}.json").write_text(text, encoding="utf-8")
        if lang == "en":
            (COMPONENT / "strings.json").write_text(text, encoding="utf-8")
    print("translations written")


if __name__ == "__main__":
    main()
