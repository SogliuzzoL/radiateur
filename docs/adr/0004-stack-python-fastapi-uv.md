# ADR-0004 : Stack Python avec FastAPI et uv

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le service tourne sur une Raspberry Pi 3 Model B+ sous Raspberry Pi OS Bookworm avec Python 3.11. Le projet est développé par une personne assistée d'agents, doit rester léger, sans chaîne de build front-end ni dépendances inutiles, et être facile à tester.

## Décision

- **Python 3.11**, version système de la Pi.
- **uv** pour la gestion de l'environnement virtuel, des dépendances et des commandes (`pyproject.toml` et `uv.lock` versionnés). Aucun usage de `pip` dans la documentation ni dans les scripts.
- **FastAPI + Uvicorn** pour l'API JSON et le service web.
- **UI statique** en HTML, CSS et JavaScript servie par l'application, sans étape de build Node ni CDN externe.
- **SQLite** via la bibliothèque standard Python pour la persistance.
- **pytest** (+ client de test FastAPI) pour les tests.
- Configuration locale chargée au démarrage depuis des variables d'environnement ou un fichier ignoré par Git, jamais en dur dans le code.

## Conséquences

### Positives

- Stack légère, adaptée aux ressources de la Pi.
- uv simplifie et accélère la gestion des dépendances et la reproductibilité via le lockfile.
- API typée et testable facilement, UI sans outillage supplémentaire.

### Négatives et risques

- uv doit être installé sur la Pi et sur les postes de développement.
- FastAPI et Uvicorn ajoutent des dépendances à maintenir, mais elles sont bien établies et légères.

## Alternatives considérées

- **Flask + pip** : suffisant fonctionnellement mais moins outillé pour la validation du schéma d'API, et `pip` est remplacé par `uv` à la demande du propriétaire.
- **Front-end avec build Node** : trop lourd pour une interface locale simple.
- **Base PostgreSQL** : inutile pour un service mono-utilisateur sur une Pi.
