# ADR-0003 : Auto-réviser chaque pull request

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le dépôt est porté par un propriétaire unique assisté d'agents IA. GitHub interdit d'approuver formellement sa propre pull request. Il faut néanmoins un contrôle qualité systématique avant chaque merge, tracé dans la PR.

## Décision

Chaque pull request fait l'objet d'une auto-revue structurée publiée en commentaire de PR avant merge :

- Revue sur cinq axes : exactitude, lisibilité et simplicité, architecture, sécurité, performance.
- Vérification des tests, du lint et du build dès qu'ils existent ; quand des tests couvrent une condition modifiée, vérifier par expérience qu'en inverser une fait échouer la suite.
- Vérification qu'aucun secret n'apparaît dans le diff.
- Constats classés `Critical`, `Required`, `Optional` ou `Nit`.
- Les constats `Critical` et `Required` sont corrigés dans la PR, puis la revue est mise à jour avant merge.
- La PR est mergée uniquement après revue complète et vérifications vertes.

## Conséquences

### Positives

- Garde-fou qualité systématique et vérifiable dans l'historique GitHub.
- Trace des points contrôlés, des corrections et des compromis acceptés.
- Fonctionne avec un seul compte GitHub malgré l'impossibilité d'auto-approuver.

### Négatives et risques

- Biais d'auteur : la même personne ou le même agent relit son propre travail. La checklist et les vérifications expérimentales limitent ce biais sans l'éliminer.
- Une revue purement formelle serait contre-productive ; chaque constat doit être factuel et étayé.

## Alternatives considérées

- **Revue humaine externe** : plus riche mais indisponible pour un projet personnel solo.
- **Aucune revue** : merge direct après développement, rejeté car contraire au besoin de qualité et de traçabilité.
- **Approbation par un second compte** : complexité administrative sans garantie de qualité réelle.
