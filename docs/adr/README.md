# Décisions d'architecture (ADR)

Ce dossier contient les décisions d'architecture du projet au format Architecture Decision Record.

## Processus

- Toute décision structurante est documentée : choix de stack, architecture, protocole, modèle de données, sécurité, dépendance majeure, outillage de release.
- Une ADR est créée à partir de `template.md`, numérotée de manière séquentielle dans un fichier `XXXX-slug.md`.
- Elle est ajoutée à l'index ci-dessous, incluse dans la PR concernée et passe par l'auto-revue comme le reste du changement.
- Une ADR acceptée n'est jamais supprimée ni réécrite. Si une décision change, une nouvelle ADR la remplace et l'ancienne passe au statut `Remplacée par ADR-XXXX`.
- Statuts possibles : `Proposé`, `Accepté`, `Remplacée par ADR-XXXX`, `Déprécié`.

## Index

| Numéro | Titre | Statut | Date |
| --- | --- | --- | --- |
| [ADR-0001](0001-adopter-gitflow.md) | Adopter Gitflow | Accepté | 2026-12-17 |
| [ADR-0002](0002-adopter-journal-decisions-architecture.md) | Adopter un journal de décisions d'architecture | Accepté | 2026-12-17 |
| [ADR-0003](0003-auto-revue-des-pull-requests.md) | Auto-réviser chaque pull request | Accepté | 2026-12-17 |
| [ADR-0004](0004-stack-python-fastapi-uv.md) | Stack Python avec FastAPI et uv | Accepté | 2026-12-17 |
| [ADR-0005](0005-service-autonome-sur-la-pi.md) | Service autonome unique sur la Raspberry Pi | Accepté | 2026-12-17 |
| [ADR-0006](0006-presence-mac-wifi.md) | Détection de présence par adresse MAC Wi-Fi | Accepté | 2026-12-17 |
| [ADR-0007](0007-modes-et-consignes.md) | Modes, consignes et priorités | Accepté | 2026-12-17 |
| [ADR-0008](0008-regulation-dht11-et-securite.md) | Régulation avec le DHT11 et règles de sécurité | Accepté | 2026-12-17 |
| [ADR-0009](0009-radio-433-codesend.md) | Réutiliser l'émetteur RF 433 MHz existant | Accepté | 2026-12-17 |
| [ADR-0010](0010-ui-locale-et-historique-sqlite.md) | Interface web locale et historique SQLite | Accepté | 2026-12-17 |
| [ADR-0011](0011-supervision-rf-par-temperature.md) | Superviser les commandes RF par l'évolution de la température | Remplacée par ADR-0016 | 2026-12-17 |
| [ADR-0012](0012-absence-par-defaut-et-surveillance-off-continue.md) | Absence par défaut au démarrage et surveillance continue du OFF | Accepté | 2026-12-17 |
| [ADR-0013](0013-regulation-pid-duty-cycle.md) | Régulation PID à sortie en duty cycle (PWM lente) | Accepté | 2026-12-17 |
| [ADR-0014](0014-fenetre-pwm-glissante.md) | Fenêtre PWM glissante en complément de la fenêtre fixe | Remplacée par ADR-0015 | 2026-12-17 |
| [ADR-0015](0015-seuils-symetriques-pwm-glissante.md) | Seuils symétriques de la fenêtre PWM glissante | Accepté | 2026-12-20 |
| [ADR-0016](0016-detection-faux-positif-off-modele-thermique.md) | Détection des faux positifs OFF par modèle thermique | Accepté | 2026-12-21 |
