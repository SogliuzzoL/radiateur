# ADR-0002 : Adopter un journal de décisions d'architecture

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le nouveau projet repart de zéro après un ancien thermostat devenu difficile à maintenir. Les choix structurants doivent être explicites, justifiés et consultables par les humains comme par les agents IA lors des évolutions futures.

## Décision

Documenter chaque décision structurante dans une ADR stockée dans `docs/adr/` :

- Fichiers numérotés `XXXX-slug.md`, créés depuis `docs/adr/template.md`.
- Contenu obligatoire : statut, date, contexte, décision, conséquences positives et négatives, alternatives considérées.
- Index maintenu dans `docs/adr/README.md`.
- Une ADR acceptée est immuable ; un changement de décision passe par une nouvelle ADR qui remplace l'ancienne.
- Une ADR est ajoutée dans la PR qui porte la décision et suit le même processus d'auto-revue.

## Conséquences

### Positives

- Mémoire des décisions et de leur raison d'être.
- Cadre commun pour les échanges entre le propriétaire, les agents et les futurs contributeurs.
- Révision facilitée : la discussion porte sur le contexte et les alternatives, pas seulement sur le diff.

### Négatives et risques

- Légère charge d'écriture à chaque décision structurante.
- Risque d'ADR trop verbeuses, à éviter en restant centrées sur la décision et ses conséquences.

## Alternatives considérées

- **Documenter les choix dans le README** : simple mais mélange l'état courant et l'historique des décisions.
- **Wiki GitHub** : hors du dépôt, donc non versionné avec le code et non relu via les PR.
- **Aucun journal** : perte du raisonnement derrière les choix, source de dérive.
