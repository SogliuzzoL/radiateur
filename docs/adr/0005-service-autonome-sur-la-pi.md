# ADR-0005 : Service autonome unique sur la Raspberry Pi

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le pilotage du radiateur dépend du capteur DHT11 et de l'émetteur RF 433 MHz branchés sur la Raspberry Pi. Le propriétaire dispose aussi d'une infrastructure auto-hébergée sur d'autres machines, mais souhaite éviter une usine à gaz et ne veut pas que le chauffage dépende d'une autre machine, d'Internet ou d'un service cloud.

## Décision

Tout le système tient dans un service unique exécuté sur la Raspberry Pi :

- régulation, détection de présence, API, UI web et historique SQLite sont dans la même application ;
- aucune dépendance d'exécution à Internet, à Home Assistant, à InfluxDB/Grafana ou à une machine distante ;
- service `systemd` dédié, redémarrage automatique, persistance de l'état en base locale ;
- accès uniquement depuis le réseau local, sans exposition publique.

L'infrastructure externe peut servir plus tard de sauvegarde ou de supervision optionnelle, sans jamais être dans le chemin critique du thermostat.

## Conséquences

### Positives

- Le thermostat continue de fonctionner même si le réseau Internet ou les autres machines tombent.
- Déploiement, diagnostic et sauvegarde simples : un dossier, un service, une base SQLite.
- Surface d'attaque réduite tant que rien n'est exposé sur Internet.

### Négatives et risques

- La carte SD de la Pi reste un point unique de défaillance ; l'écriture limitée et une sauvegarde de la base sont nécessaires.
- Pas de tableau de bord distant sans passer par le réseau local ou un accès privé.

## Alternatives considérées

- **Home Assistant comme cerveau** : plus riche mais dépendance supplémentaire, et le propriétaire n'en a plus.
- **Service sur une machine externe pilotant la Pi à distance** : ajoute latence, pannes réseau et complexité.
- **Double architecture local + cloud** : hors périmètre pour une première version.
