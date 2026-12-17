# Contribuer

## Workflow Gitflow

| Branche | Rôle | Créée depuis | Fusionnée dans |
| --- | --- | --- | --- |
| `main` | Versions stables taguées | — | — |
| `develop` | Intégration continue | `main` (initiale) | — |
| `feature/<sujet>` | Nouvelle fonctionnalité | `develop` | `develop` |
| `fix/<sujet>` | Correction non urgente | `develop` | `develop` |
| `chore/<sujet>` | Outillage, dépendances, configuration | `develop` | `develop` |
| `docs/<sujet>` | Documentation | `develop` | `develop` |
| `refactor/<sujet>` | Refactoring sans changement de comportement | `develop` | `develop` |
| `release/<x.y.z>` | Préparation d'une version | `develop` | `main` puis retour vers `develop` |
| `hotfix/<x.y.z>` | Correction urgente en production | `main` | `main` puis retour vers `develop` |

Règles :

- Interdiction de pousser directement sur `main` et `develop`.
- Une PR cible `develop`, sauf `release/*` et `hotfix/*` qui ciblent `main`.
- Merge avec un merge commit (pas de squash, pas de rebase sur les branches partagées).
- La branche de travail est supprimée après merge.
- Les branches restent courtes : viser un merge en quelques jours.
- Une PR correspond à un changement logique. Viser environ 100 lignes modifiées, 300 maximum pour un changement cohérent, et découper au-delà. Une PR de plus de 1000 lignes doit être scindée.

## Commits

Format Conventional Commits en anglais :

```text
<type>: <description courte à l'impératif>

<corps expliquant le pourquoi, pas seulement le quoi>
```

Types principaux : `feat`, `fix`, `docs`, `refactor`, `test`, `chore`.

- Un commit fait une seule chose et reste atomique.
- Ne pas mélanger formatage et changement de comportement.
- Ne pas commiter de secret, de fichier `.env`, de dossier `env/`, de build ou de dépendances installées.

## Pull requests

1. Remplir le modèle `.github/pull_request_template.md`.
2. Vérifier que la branche est à jour par rapport à `develop`.
3. Poster une auto-revue structurée en commentaire de PR.
4. Corriger les constats `Critical` et `Required` avant merge.
5. Merger avec un merge commit, puis supprimer la branche.

### Auto-revue structurée

Chaque PR est relue sur cinq axes :

- **Exactitude** : le changement fait ce qu'il annonce, les cas limites et erreurs sont traités, les tests couvrent le comportement. Quand des tests existent, vérifier par expérience qu'inverser une condition fait échouer la suite.
- **Lisibilité** : noms clairs, contrôle de flux simple, pas de complexité inutile.
- **Architecture** : respect des patterns, pas de couplage inutile, abstraction au bon niveau, pas de logique métier dans un module partagé.
- **Sécurité** : validation des entrées, pas de secret exposé, permissions vérifiées, sources externes traitées comme non fiables.
- **Performance** : pas de boucle non bornée, pas de requête en boucle, opérations coûteuses hors des chemins chauds.

Les constats sont classés `Critical` (bloque le merge), `Required` (à corriger avant merge), `Optional` (suggestion) ou `Nit` (détail de style).

## Décisions d'architecture

Toute décision structurante donne lieu à une ADR dans `docs/adr/` :

1. Copier `docs/adr/template.md` dans `docs/adr/XXXX-slug.md` avec le numéro suivant.
2. Décrire le contexte, la décision, les conséquences et les alternatives.
3. Ajouter l'ADR à l'index `docs/adr/README.md`.
4. Inclure l'ADR dans la PR concernée et la faire relire via l'auto-revue.

## Releases

1. Créer `release/x.y.z` depuis `develop`.
2. Mettre à jour `CHANGELOG.md` et la version du projet si applicable.
3. Ouvrir une PR vers `main`, auto-révisée et mergée.
4. Créer un tag annoté `vx.y.z` sur `main` et le pousser.
5. Ouvrir une PR de retour de `main` vers `develop` pour synchroniser l'historique.

Le versioning suit SemVer. Les hotfix suivent le même principe depuis `main`.

## Confidentialité : dépôt public

Ce dépôt est public. Ne jamais y publier de donnée personnelle ou d'infrastructure privée :

- adresses IP réelles, publiques ou locales ;
- noms d'hôtes, noms de machines, noms de nœuds d'infrastructure ou topologie réseau ;
- domaines personnels, adresses e-mail, numéros de téléphone ;
- adresses MAC, identifiants d'appareils, nom d'un téléphone ou d'une montre ;
- chemins contenant un nom d'utilisateur, identifiants de connexion ;
- clés, tokens, mots de passe, codes RF réels ;
- localisation, horaires de présence, de sommeil ou de vacances.

Les exemples et la documentation utilisent des valeurs fictives : plages d'adresses réservées à la documentation (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), domaines `example.com` ou `example.org`, noms génériques comme `phone.local`. Les valeurs réelles vivent dans la configuration locale ignorée par Git.

Avant de coller un log, une sortie de commande ou une capture, l'expurger. En cas de fuite accidentelle, prévenir le propriétaire, retirer la donnée, faire tourner tout secret exposé et le signaler dans la PR. Un commit de suppression ne suffit pas : l'historique Git conserve la donnée.

## Sécurité

Ne jamais commiter de secret. Voir `SECURITY.md` pour signaler une vulnérabilité.
