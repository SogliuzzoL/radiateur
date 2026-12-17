# Changelog

Tous les changements notables de ce projet sont documentés dans ce fichier.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le versioning suit [SemVer](https://semver.org/lang/fr/).

## [Unreleased]

### Added

- ADR-0004 à ADR-0010 : stack Python/FastAPI/uv, service autonome sur la Pi, présence par MAC Wi-Fi, modes et consignes (présent 21 °C, absent 15 °C, sommeil 18 °C, vacances arrêt), régulation DHT11 et sécurité, radio 433 MHz existante, UI locale et historique SQLite.

## [0.1.0] - 2026-12-17

### Added

- Initialisation du dépôt et de la licence MIT.
- Gouvernance du projet : `AGENTS.md`, guide de contribution et workflow Gitflow.
- Journal des décisions d'architecture (`docs/adr/`) avec le processus ADR et les trois premières décisions.
- Règles de confidentialité pour dépôt public dans `AGENTS.md`, `CONTRIBUTING.md` et `SECURITY.md`.
- Modèle de pull request avec auto-revue structurée.
- Contexte de l'ancien système documenté dans `docs/legacy-context.md`, expurgé des données privées.
- Configuration éditeur, git et hooks de pré-commit génériques.
