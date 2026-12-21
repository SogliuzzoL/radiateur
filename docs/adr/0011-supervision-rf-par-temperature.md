# ADR-0011 : Superviser les commandes RF par l'évolution de la température

- **Statut** : Remplacée par ADR-0016
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

L'antenne RF 433 MHz de la Raspberry Pi est faible et la prise du radiateur manque parfois une trame. La commande RF est en boucle ouverte : le service croit avoir allumé ou éteint le radiateur dès que le binaire `codesend` a été exécuté, sans savoir si la prise a reçu le signal. La température ambiante évolue avec une inertie thermique importante, mais elle reste la seule mesure disponible pour vérifier l'effet réel d'une commande.

## Décision

Ajouter une supervision des commandes RF fondée sur la variation de température :

- Après un envoi **ON**, mémoriser la température de référence et l'instant d'envoi. Si la température dépasse la référence d'au moins `confirmation_delta_c` (0,5 °C par défaut), la commande est marquée confirmée. Si la fenêtre `confirmation_window_s` (900 s par défaut) s'écoule sans hausse suffisante, la trame ON est renvoyée et le compteur de renvois est incrémenté.
- Après un envoi **OFF**, attendre la fenêtre de confirmation. Si la température a augmenté d'au moins `confirmation_delta_c`, la trame OFF est renvoyée et la référence est réinitialisée ; sinon la commande est marquée confirmée.
- Chaque renvoi et chaque confirmation produisent un événement (`rf_retry`, `rf_confirmed`) avec la température, la référence et la variation.
- L'état de supervision est exposé dans `/api/status` (`rf_supervision`) et affiché dans l'interface web.
- La fenêtre et le seuil sont configurables dans la section `[rf]` de la configuration locale.
- La supervision ne remplace pas les sécurités existantes ; elle s'ajoute après la logique de régulation et ne s'applique pas quand le capteur est en défaut.

## Conséquences

### Positives

- Un signal manqué est automatiquement renvoyé sans intervention manuelle.
- L'utilisateur voit si la consigne a eu un effet thermique réel et combien de renvois ont eu lieu.
- Aucun nouveau matériel n'est nécessaire.

### Négatives et risques

- L'inertie thermique peut provoquer des renvois inutiles si la fenêtre est trop courte ; les trames ON/OFF étant idempotentes, le risque est faible et le réglage est configurable.
- Une hausse due à une autre source (soleil, cuisson) peut confirmer à tort un allumage ; le renvoi périodique reste sans danger.
- Les renvois répètent la trame complète et bloquent brièvement la boucle pendant l'émission.

## Alternatives considérées

- **Retour d'état réel de la prise** : nécessiterait un matériel ou un protocole supplémentaire.
- **Renvoyer systématiquement la commande en boucle** : simple mais bruyant et sans preuve d'effet sur la température.
- **Modèle prédictif de montée en température** : plus précis mais complexe et dépendant de la pièce, hors périmètre pour la v1.
