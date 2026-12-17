# ADR-0001 : Adopter Gitflow

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le dépôt est public et hébergera un projet personnel avec des releases stables. Le propriétaire souhaite un historique lisible, des PR systématiques avec revue et une séparation nette entre l'intégration et la production.

## Décision

Adopter Gitflow :

- `main` contient uniquement les versions stables taguées.
- `develop` est la branche d'intégration.
- Les branches `feature/*`, `fix/*`, `chore/*`, `docs/*` et `refactor/*` partent de `develop` et y retournent par PR.
- Les branches `release/x.y.z` partent de `develop` et sont fusionnées dans `main` par PR, puis `main` est ramené dans `develop`.
- Les branches `hotfix/x.y.z` partent de `main` et sont fusionnées dans `main` puis dans `develop`.
- Tout changement passe par une PR avec auto-revue structurée avant merge.
- Les merges se font en merge commit, sans squash ni rebase sur les branches partagées.
- Les branches de travail sont supprimées après merge.
- Chaque release sur `main` reçoit un tag annoté `vx.y.z` conforme à SemVer.

## Conséquences

### Positives

- Historique clair et traçable, avec des PR revues et des décisions documentées.
- Production protégée des changements non validés.
- Processus de release explicite et reproductible grâce aux tags.

### Négatives et risques

- Plus de cérémonie qu'une approche trunk-based pour un projet solo.
- Risque de branches longues si le merge n'est pas fait rapidement, à compenser par des PR petites et fréquentes.

## Alternatives considérées

- **Trunk-based development** : plus simple et plus rapide, mais ne correspond pas au workflow demandé.
- **GitHub Flow** : une seule branche principale et des PR courtes, sans branche `develop` ni branches de release, rejeté pour la même raison.
