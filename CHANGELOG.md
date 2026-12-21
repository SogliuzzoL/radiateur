# Changelog

Tous les changements notables de ce projet sont documentés dans ce fichier.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le versioning suit [SemVer](https://semver.org/lang/fr/).

## [0.9.1] - 2026-12-21

### Fixed

- En-têtes `Cache-Control: no-store` sur l'interface et les fichiers statiques pour éviter qu'un ancien HTML soit associé au nouveau JavaScript après mise à jour.

## [0.9.0] - 2026-12-21

### Added

- Bandeau d'état actuel en langage clair expliquant la chauffe, la pause PWM ou l'arrêt du radiateur.
- Badges séparés pour le statut RF et la prédiction du modèle thermique.

### Changed

- Réglages PID et PWM repliés par défaut derrière « Modifier les réglages ».
- Tableau de bord allégé : statistiques PID simplifiées et renvois RF rapides masqués de la liste des événements.

## [0.8.1] - 2026-12-21

### Fixed

- Détection des faux positifs de confirmation RF OFF par modèle thermique FOPDT : renvoi immédiat de la trame OFF lorsque la température dépasse la baisse prédite de plus de 0,3 °C.
- Exposition de la prédiction et du résidu thermique dans `/api/status` et l'interface.

## [0.8.0] - 2026-12-21

### Added

- Plages 3 h et 6 h dans le sélecteur du graphique d'historique.

## [0.7.0] - 2026-12-20

### Added

- Boutons 30 min et 1 h sur le graphique d'historique, avec prise en charge des durées fractionnaires par l'API `/api/history`.

## [0.6.0] - 2026-12-20

### Added

- Rapport comparant les stratégies de modulation PWM (fenêtres fixe, glissante, symétrique, exponentielle et delta-sigma), avec calculs, simulations, essais et recommandation d'une fenêtre glissante symétrique à ±30 s.
- Paramètre `sliding_band_s` réglable dans la configuration, l'API et l'UI pour la fenêtre glissante.

### Fixed

- Fenêtre PWM glissante à seuils symétriques ±30 s : suppression du biais de sous-livraison de 4 à 6 % et du plafond de puissance à 93,9 %, avec maintien du chauffage continu à forte demande.

## [0.5.3] - 2026-12-18

### Fixed

- Rafraîchissement périodique de la commande RF courante (`state_refresh_interval_s`, 300 s) pour resynchroniser la prise même si une trame OFF ou ON a été perdue.
- Correction des événements `rf_confirmed` OFF répétés à chaque cycle.

## [0.5.2] - 2026-12-17

### Fixed

- Renvois RF rapides après chaque changement d'état (toutes les 20 s, 3 fois par défaut) pour couvrir les impulsions PWM courtes qu'une supervision basée sur la température ne peut pas confirmer avant l'extinction.

## [0.5.1] - 2026-12-17

### Changed

- Résultats de calibration PID et comparaison des fenêtres PWM documentés.

## [0.5.0] - 2026-12-17

### Added

- Fenêtre PWM glissante (`pwm_mode = "sliding"`) sélectionnable dans l'UI et l'API, en complément de la fenêtre fixe.
- ADR-0014 documentant la fenêtre glissante.

### Changed

- Refonte de l'interface web : cartes de synthèse, mise en page responsive, badge de contrôleur, visualisation du duty cycle PID (barre de progression, temps ON prévu, phase, u(t), intégrale), aide intégrée sur le PID et meilleure hiérarchie visuelle.

## [0.4.2] - 2026-12-17

### Fixed

- Présence : utilisation d'`arping` ciblé sur l'IP du téléphone avant le repli `arp-scan --localnet`, plus fiable face à la veille Wi-Fi Android.

## [0.4.1] - 2026-12-17

### Fixed

- Détection de présence : scan ARP ciblé sur l'IP configurée du téléphone (fiable et rapide) avec repli automatique sur le balayage complet du réseau local.

## [0.4.0] - 2026-12-17

### Added

- Courbe d'humidité relative dans le graphique d'historique, sur un axe dédié à droite.
- Régulation PID à sortie en duty cycle (PWM lente 15 min ou 1 h) avec réglage à chaud de Kp, Ki, Kd et de la période dans l'UI et via `/api/control`, en complément du mode hystérésis.
- ADR-0013 documentant la régulation PID.

## [0.3.1] - 2026-12-17

### Fixed

- La présence démarre en état absent : sans téléphone détecté au démarrage, le thermostat passe immédiatement en mode absent (15 °C) au lieu de chauffer pendant le délai de grâce.
- La surveillance du signal OFF continue après une première confirmation : toute hausse ultérieure de la température déclenche un renvoi du OFF.
- ADR-0012 documentant ces règles de sécurité.

## [0.3.0] - 2026-12-17

### Added

- Supervision RF par la température : renvoi du signal ON si la température ne monte pas assez vite, renvoi du signal OFF si elle continue de monter après l'arrêt, confirmation, compteur de renvois et événements dédiés.
- Affichage de l'état de supervision RF dans l'interface web et dans `/api/status`.
- ADR-0011 documentant la supervision RF.

## [0.2.1] - 2026-12-17

### Fixed

- Ajout de `RPi.GPIO` à l'extra matériel, requis par Blinka pour le DHT11 sur la Raspberry Pi.
- Parseur `arp-scan` : lecture de la MAC dans les colonnes de sortie réelles (IP, MAC, constructeur).

## [0.2.0] - 2026-12-17

### Added

- ADR-0004 à ADR-0010 : stack Python/FastAPI/uv, service autonome sur la Pi, présence par MAC Wi-Fi, modes et consignes (présent 21 °C, absent 15 °C, sommeil 18 °C, vacances arrêt), régulation DHT11 et sécurité, radio 433 MHz existante, UI locale et historique SQLite.
- Cœur du thermostat : configuration TOML validée, stockage SQLite, capteur DHT11 lissé, émetteur RF 433 MHz, détection de présence par MAC, moteur de modes et sécurités, tests pytest et lint Ruff.
- API FastAPI (`/api/status`, `/api/setpoints`, `/api/vacation`, `/api/presence/override`, `/api/sleep/override`, `/api/safety/reset`, `/api/history`, `/api/events`, `/healthz`).
- Interface web locale responsive avec graphiques 24 h / 7 j et journal d'événements.
- Exemple de configuration `config.example.toml` et unité systemd `deploy/radiateur.service`.

## [0.1.0] - 2026-12-17

### Added

- Initialisation du dépôt et de la licence MIT.
- Gouvernance du projet : `AGENTS.md`, guide de contribution et workflow Gitflow.
- Journal des décisions d'architecture (`docs/adr/`) avec le processus ADR et les trois premières décisions.
- Règles de confidentialité pour dépôt public dans `AGENTS.md`, `CONTRIBUTING.md` et `SECURITY.md`.
- Modèle de pull request avec auto-revue structurée.
- Contexte de l'ancien système documenté dans `docs/legacy-context.md`, expurgé des données privées.
- Configuration éditeur, git et hooks de pré-commit génériques.
