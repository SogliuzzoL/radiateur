# ADR-0009 : Réutiliser l'émetteur RF 433 MHz existant

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

L'émetteur RF 433 MHz fonctionne déjà avec le binaire `codesend` compilé sur la Raspberry Pi, configuré pour des trames de 32 bits. Réécrire le protocole radio présente un risque de régression matérielle sans bénéfice immédiat. Les codes réels ne doivent pas être publiés dans le dépôt public.

## Décision

- Conserver l'émetteur et le binaire `codesend` existants dans un premier temps.
- Encapsuler l'appel derrière une interface `RfTransmitter` avec une implémentation réelle et une implémentation factice pour les tests.
- Appeler le binaire via `subprocess.run` avec une liste d'arguments, sans shell, avec timeout et vérification du code de retour.
- Répéter chaque trame plusieurs fois (nombre configurable) pour fiabiliser la réception.
- Chemin du binaire, broche et codes allumage/extinction fournis par la configuration locale ignorée par Git.
- Les journaux publics ne doivent jamais afficher les codes réels.

## Conséquences

### Positives

- Risque matériel minimal et compatibilité immédiate avec le radiateur existant.
- Code testable sans matériel grâce à l'interface.
- Aucun secret RF dans le dépôt.

### Négatives et risques

- Dépendance à un binaire externe compilé manuellement et à wiringPi.
- Pas de retour d'état réel de la prise ; l'état est une estimation logique.

## Alternatives considérées

- **Piloter le 433 MHz directement en Python** : supprimerait la dépendance au binaire mais demande de reproduire finement le protocole radio, hors périmètre initial.
- **Remplacer la prise par une prise connectée IP** : changement matériel non demandé.
