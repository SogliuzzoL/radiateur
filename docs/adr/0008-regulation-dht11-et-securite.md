# ADR-0008 : Régulation avec le DHT11 et règles de sécurité

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le capteur DHT11 est conservé pour le moment. Il est lent, arrondit à 1 °C, a une précision de l'ordre de ±2 °C et échoue parfois à la lecture. Le radiateur est tout-ou-rien à 100 % et la commande RF n'offre aucun retour d'état réel. Une défaillance du capteur ou du service ne doit pas laisser le radiateur chauffer sans contrôle.

## Décision

- Lecture du capteur toutes les 10 à 15 secondes ; les erreurs de lecture sont rejetées et journalisées sans arrêter la boucle.
- Lissage par médiane sur les dernières lectures valides et **offset de calibration configurable** pour compenser la dérive du capteur.
- Régulation par **hystérésis** configurable, **1 °C par défaut**, avec un temps minimal entre deux commutations.
- Sécurité capteur : après un délai configurable sans lecture valide (par défaut quelques minutes), envoi de la commande d'extinction RF et passage dans un état « défaut capteur » visible dans l'UI.
- Garde-fou de durée maximale de chauffe continue configurable, avec extinction et signalement si dépassement.
- Au démarrage du service et après redémarrage, l'état est réévalué à partir de la température courante ; aucune restauration aveugle d'un état « allumé ».
- Toute extinction envoie la trame RF plusieurs fois.

## Conséquences

### Positives

- Fonctionne avec le matériel existant sans nouveau capteur.
- Comportement déterministe et testable avec des lectures simulées.
- Défaillance du capteur ou blocage prolongé ne laisse pas le radiateur allumé indéfiniment.

### Négatives et risques

- La précision réelle reste limitée par le DHT11 ; la régulation est relative au capteur et à son placement.
- Les garde-fous de durée peuvent couper la chauffe dans un logement très froid avant d'atteindre la consigne ; la valeur doit être choisie avec soin et signalée dans l'UI.

## Alternatives considérées

- **Changer de capteur** : écarté à ce stade par le propriétaire.
- **PID** : inutile avec un radiateur tout-ou-rien et un capteur à résolution de 1 °C.
- **Continuer à chauffer sur la dernière valeur en cas de panne capteur** : dangereux, rejeté.
