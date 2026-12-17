# Radiateur

Nouvelle version propre du thermostat pour radiateur piloté en RF 433 MHz sur Raspberry Pi.

## Statut

Dépôt initialisé, en attente des spécifications fonctionnelles du nouveau projet. Les choix de stack et d'architecture seront documentés par des ADR avant toute implémentation.

## Contexte

Ce projet remplace l'ancien dépôt [Thermostat-Radiateur](https://github.com/SogliuzzoL/Thermostat-Radiateur). Le matériel hérité est décrit dans [docs/legacy-context.md](docs/legacy-context.md) : ce document décrit l'existant et ne préjuge pas des choix du nouveau projet.

## Organisation du dépôt

- `AGENTS.md` : règles destinées aux agents IA et aux contributeurs automatiques.
- `CONTRIBUTING.md` : workflow Gitflow, conventions de commit, processus de PR et de release.
- `docs/adr/` : décisions d'architecture (ADR) et leur modèle.
- `docs/legacy-context.md` : inventaire de l'ancien système sur la Raspberry Pi.
- `CHANGELOG.md` : historique des versions.
- `SECURITY.md` : signalement des vulnérabilités.

## Workflow Git

Le dépôt suit Gitflow :

- `main` : versions stables et taguées.
- `develop` : branche d'intégration.
- `feature/*`, `fix/*`, `chore/*`, `docs/*`, `refactor/*` : branches de travail créées depuis `develop`.
- `release/*` : préparation d'une release depuis `develop` vers `main`.
- `hotfix/*` : correction urgente depuis `main`.

Tout changement passe par une pull request auto-révisée avant merge. Voir [CONTRIBUTING.md](CONTRIBUTING.md) et l'[ADR 0001](docs/adr/0001-adopter-gitflow.md).

## Feuille de route

À définir avec le propriétaire du projet (périmètre fonctionnel, stack, intégrations, interface de pilotage).

## Licence

MIT, voir [LICENSE](LICENSE).
