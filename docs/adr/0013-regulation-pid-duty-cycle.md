# ADR-0013 : Régulation PID à sortie en duty cycle (PWM lente)

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le radiateur à huile a une forte inertie thermique ; l'hystérésis simple peut provoquer des dépassements ou des cycles peu adaptés. Le propriétaire souhaite tester une régulation PID dont la sortie `u(t) ∈ [0, 1]` représente un taux d'activité appliqué sur une période de temps proportionnel (par exemple 15 min ou 1 h). Le matériel reste une prise tout-ou-rien pilotée en RF 433 MHz.

## Décision

Ajouter un mode de régulation PID sélectionnable dans l'UI et via l'API, sans supprimer le mode hystérésis :

- PID chauffage avec sortie normalisée `u = Kp·e + I + Kd·dT/dt`, bornée dans `[0, 1]`, où `e = consigne - température`.
- Gains configurables : `Kp` (fraction par °C), `Ki` (fraction par °C et par minute), `Kd` (fraction par °C par minute), avec terme dérivé lissé sur la mesure de température.
- Anti-windup par intégration conditionnelle : l'intégrale est bornée dans `[0, 1]` et n'accumule pas quand la sortie est saturée dans la même direction.
- Conversion de `u` en créneaux ON/OFF par un ordonnanceur PWM sur période fixe configurable (`period_s`, 900 s ou 3600 s dans l'UI) : le radiateur est allumé pendant `u × période` en début de période puis éteint le reste de la période. Les impulsions trop courtes (< 60 s) sont ignorées et les temps OFF trop courts (< 60 s) sont absorbés dans un ON continu.
- Les paramètres PID, la période et le mode de régulation sont persistés avec les autres réglages d'exécution et modifiables à chaud dans l'UI.
- Les sécurités existantes restent prioritaires : défaut capteur, surchauffe, durée maximale de chauffe, vacances, présence et supervision RF ne sont pas contournées. Un changement de consigne, de mode, de contrôleur ou une sortie de sécurité réinitialise l'état PID et la période PWM.
- Le mode hystérésis reste le mode par défaut.

## Conséquences

### Positives

- Permet de tester une régulation plus douce et de comparer 15 min et 1 h sur le radiateur à huile.
- Réglable en direct sans redéploiement.
- Sortie bornée et anti-windup, compatible avec un actionneur tout-ou-rien.

### Négatives et risques

- Les gains par défaut sont un point de départ à ajuster selon la pièce et l'inertie ; un mauvais réglage peut provoquer dépassement ou cycles longs.
- La période PWM et la supervision RF peuvent interagir : des renvois RF sont possibles si la montée en température est plus lente que la fenêtre de confirmation.
- La dérivée est sensible au bruit du DHT11 ; elle est lissée et vaut 0 par défaut (`Kd = 0`).

## Alternatives considérées

- **Remplacer l'hystérésis par le PID** : rejeté, on veut pouvoir comparer les deux et revenir facilement en arrière.
- **PID à sortie continue avec variateur de puissance** : impossible avec la prise RF tout-ou-rien.
- **PWM à impulsions réparties uniformément** : plus complexe pour un gain réel limité face à l'inertie du radiateur à huile.
