# ADR-0010 : Interface web locale et historique SQLite

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le propriétaire veut consulter l'état du radiateur, ajuster les consignes et garder un historique local sans gérer une base externe ni un service de tableau de bord. L'ancienne pile InfluxDB/Grafana n'est plus disponible et n'est pas souhaitée pour cette version.

## Décision

- **UI web locale** responsive servie par l'application FastAPI, en HTML/CSS/JS statiques sans CDN externe.
- Affichage de la température, de l'humidité, du mode effectif, de la consigne, de l'état du radiateur et de la santé du capteur.
- Contrôles : réglage des consignes, activation des vacances avec date de fin optionnelle, mode sommeil manuel, forçage présent/absent.
- Graphiques 24 heures et 7 jours et liste des derniers événements.
- **Historique SQLite local** :
  - mesures enregistrées toutes les 30 à 60 secondes pour limiter l'usure de la carte SD ;
  - événements de changement d'état, de mode et de commande ;
  - rétention configurable (par exemple 30 jours de mesures brutes puis agrégats horaires) avec purge régulière.
- API JSON locale pour l'UI et de futurs déclencheurs internes ; pas d'exposition publique.

## Conséquences

### Positives

- Aucune dépendance à InfluxDB, Grafana ou Internet.
- Consultation et contrôle faciles depuis un navigateur du réseau local.
- Historique exploitable et sauvegardable en copiant un seul fichier.

### Négatives et risques

- L'UI est volontairement simple, sans authentification forte tant qu'elle reste sur le réseau local.
- L'écriture sur carte SD use le support ; l'échantillonnage espacé et une rétention bornée limitent le risque.

## Alternatives considérées

- **InfluxDB + Grafana** : trop lourd et hors service chez le propriétaire.
- **Interface en ligne de commande uniquement** : moins pratique pour consulter les graphiques et ajuster les consignes.
- **Stockage JSON** : suffisant pour l'état mais moins adapté aux requêtes d'historique.
