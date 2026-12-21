# ADR-0016 : Détection des faux positifs OFF par modèle thermique

- **Statut** : Accepté
- **Date** : 2026-12-21
- **Décideurs** : SogliuzzoL

## Contexte

Le 21 décembre 2026, la prise RF est restée allumée après un ordre OFF alors que le service la croyait éteinte. La supervision par simple variation de température a confirmé le OFF avec une hausse de 0,3 °C sur 15 min, puis n'a renvoyé le OFF que plusieurs fois sans détecter que la température continuait de monter lentement pendant plus de trois heures. Le modèle FOPDT identifié le 20 décembre fournit le gain K = 1,974 °C, la constante de temps τ = 68 min et le retard θ = 12 min.

## Décision

Compléter la supervision OFF par une prédiction thermique fondée sur le modèle d'ordre 1 :

- au moment d'un ordre OFF, le service relit les mesures récentes (6 h) et rejoue le modèle FOPDT sur l'historique logique de chauffe ;
- la température de base est recalée sur la mesure courante pour absorber les écarts de saison ou de pièce ;
- le modèle prédit la variation attendue après l'arrêt, y compris la queue thermique liée au retard et à l'inertie ;
- si la température mesurée dépasse la prédiction de plus de `false_off_delta_c` (0,3 °C par défaut) après le retard, la confirmation OFF est déclarée faux positif, la trame OFF est renvoyée immédiatement et la vérification redémarre ;
- les paramètres du modèle sont configurables dans la section `[thermal]` de la configuration locale ;
- l'état `model_expected_delta_c`, `model_residual_c` et `model_false_off_detected` est exposé dans `/api/status` et affiché dans l'interface.

La supervision ON existante et les sécurités du thermostat ne changent pas.

## Conséquences

### Positives

- Détection d'une prise restée ON malgré le OFF en environ 15 à 30 min au lieu de plusieurs heures.
- Renvoi automatique de trames OFF supplémentaires tant que la hausse contredit le modèle.
- Aucun matériel supplémentaire, la mesure de température existante suffit.

### Négatives et risques

- Une autre source de chaleur peut produire un résidu positif et déclencher des renvois OFF sans danger.
- Le modèle dépend de la pièce et doit être réidentifié si le radiateur ou l'isolation changent.
- Un historique trop court désactive la détection modelée et retombe sur la supervision par seuil.

## Alternatives considérées

- **Seuil de température unique plus bas** : rejeté, il produit des renvois inutiles pendant la queue thermique normale et ne distingue pas une inertie légitime d'une chauffe persistante.
- **Retour d'état matériel de la prise** : souhaitable à terme mais aucun capteur de puissance n'est disponible actuellement.
- **Modèle d'ordre supérieur** : rejeté pour le hotfix, le FOPDT suffit à détecter une tendance persistante avec un coût négligeable.
