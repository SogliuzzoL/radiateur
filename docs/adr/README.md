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
