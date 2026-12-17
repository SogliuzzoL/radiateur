# AGENTS.md

Ce fichier décrit les règles que tout agent IA ou contributeur automatique doit respecter sur ce dépôt.

## Contexte du projet

- **Radiateur** est la réécriture propre d'un thermostat Raspberry Pi pilotant un radiateur par RF 433 MHz.
- Le périmètre fonctionnel et la stack technique seront précisés par le propriétaire du projet puis documentés dans des ADR. Tant que ce n'est pas fait, ne pas inventer d'architecture ni ajouter de dépendances.
- Le matériel hérité est décrit dans `docs/legacy-context.md`. Ce document est informatif et non contractuel.

## Règles non négociables

1. **Gitflow strict** : ne jamais pousser directement sur `main` ni sur `develop`. Tout changement passe par une pull request.
2. **Branches** : créer `feature/<sujet>`, `fix/<sujet>`, `chore/<sujet>`, `docs/<sujet>` ou `refactor/<sujet>` depuis `develop` à jour. Les branches `release/*` partent de `develop` et les `hotfix/*` de `main`.
3. **Commits atomiques** : un commit fait une seule chose. Utiliser les Conventional Commits en anglais : `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`. Le corps du message explique le pourquoi.
4. **PR obligatoire** : toute PR cible `develop`, sauf `release/*` et `hotfix/*` qui ciblent `main`. Elle utilise le modèle `.github/pull_request_template.md`.
5. **Auto-revue obligatoire** : chaque PR reçoit une revue structurée postée sur la PR avant merge, couvrant les cinq axes : exactitude, lisibilité, architecture, sécurité, performance. Classer les constats en `Critical`, `Required`, `Optional`, `Nit`. Corriger les constats bloquants avant de merger.
6. **Merge commit uniquement** : pas de squash ni de rebase sur les branches partagées. Supprimer la branche de travail après merge.
7. **ADR** : toute décision structurante (stack, architecture, protocole, sécurité, dépendance majeure) fait l'objet d'une ADR dans `docs/adr/` en suivant le modèle. Ne jamais supprimer une ADR : la remplacer par une nouvelle avec un statut `Remplacée par ADR-XXXX`.
8. **Secrets** : aucun mot de passe, token, clé privée ou configuration sensible dans le dépôt. Tout passe par des variables d'environnement et un fichier `.env` ignoré. Ne pas afficher de secret dans les logs, les PR ou les messages de commit.
9. **Confidentialité (dépôt public)** : ce dépôt est public. Ne jamais y écrire de donnée personnelle ou d'infrastructure privée : adresses IP réelles (LAN ou publiques), noms d'hôtes ou de machines internes, noms de nœuds d'infrastructure, domaines personnels, adresses e-mail, numéros de téléphone, adresses MAC ou identifiants d'appareils, chemins contenant un nom d'utilisateur, clés, tokens, topologie réseau, localisation, habitudes de présence ou de sommeil, codes RF réels. Utiliser des valeurs fictives de documentation (`192.0.2.10`, `198.51.100.42`, `example.com`, `phone.local`, `user@example.com`), conformément aux plages réservées à la documentation. Expurger les logs, captures et sorties de commandes avant de les coller dans une PR, une issue ou un commit. Toute valeur réelle passe par la configuration locale ignorée par Git. En cas de fuite accidentelle, prévenir le propriétaire, retirer la donnée, faire tourner tout secret exposé et le signaler dans la PR ; un simple commit de suppression ne suffit pas car l'historique la conserve.
10. **Qualité** : toute logique testable doit être couverte par des tests. Aucun merge sans vérifications vertes (tests, lint, formatage) dès que la stack est en place. Ne pas laisser de code mort ni de `TODO` sans issue associée.
11. **Documentation** : la documentation est rédigée en français. Le code, les identifiants et les messages de commit sont en anglais. Mettre à jour le README, la documentation et `CHANGELOG.md` (section `Unreleased`) dans la même PR que le changement.
12. **Périmètre** : ne pas modifier l'ancien dépôt `SogliuzzoL/Thermostat-Radiateur`. Ne pas effectuer de changement hors sujet dans une PR.

## Déroulé attendu pour une tâche

1. Lire `AGENTS.md`, `CONTRIBUTING.md`, les ADR et la documentation concernée.
2. Se placer sur `develop`, récupérer les derniers changements et créer une branche de travail.
3. Découper le travail en commits atomiques et vérifier chaque incrément.
4. Ouvrir une PR vers `develop` avec le modèle rempli.
5. Poster l'auto-revue structurée (les comptes personnels ne peuvent pas approuver formellement leur propre PR, la revue est donc publiée en commentaire de PR), corriger les points `Critical` et `Required`, puis relancer les vérifications.
6. Merger avec un merge commit et supprimer la branche.
7. Pour une release : branche `release/x.y.z` depuis `develop`, PR vers `main`, auto-revue, merge, tag annoté `vx.y.z`, puis PR de retour de `main` vers `develop`.

## Vérifications avant commit

- `git diff --staged` relu.
- Aucun secret : `git diff --staged -i -G'password|secret|api_key|token|private key' --name-only` ne doit rien remonter, ou seulement des fichiers légitimes relus.
- Aucune donnée personnelle ni d'infrastructure privée dans le diff (IP réelles, noms de machines, domaines personnels, MAC, codes RF réels, e-mails, chemins avec nom d'utilisateur). Vérifier aussi les exemples, les tests, les logs et les messages de commit.
- Tests et lint exécutés dès qu'ils existent.
- `CHANGELOG.md` et documentation à jour si le comportement change.

## Commandes du projet

Outil de gestion Python : **uv** (ne pas utiliser `pip`).

- Installer l'environnement de développement : `uv sync`
- Lancer les tests : `uv run pytest -q`
- Lancer le lint : `uv run ruff check .`
- Lancer le service en local : `RADIATEUR_CONFIG=config.local.toml uv run radiateur`
- Installer l'extra matériel sur la Raspberry Pi : `uv sync --extra hardware`
- Exemple de configuration : copier `config.example.toml` vers `config.local.toml` et remplacer les valeurs factices (MAC, codes RF, chemins). Ne jamais committer la configuration réelle.
