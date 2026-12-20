# ADR-0015 : Seuils symétriques de la fenêtre PWM glissante

- **Statut** : Accepté
- **Date** : 2026-12-20
- **Décideurs** : SogliuzzoL

## Contexte

L'ordonnanceur `SlidingWindowPwmScheduler` défini par l'ADR-0014 allumait le radiateur lorsque le déficit de chauffe atteignait `min_pulse_s` et l'éteignait lorsque la cible était atteinte. Ce seuil asymétrique sous-livrait le duty de 4 à 6 % et imposait une extinction de 60 s toutes les 15 min même pour une demande de 100 %. L'étude comparative des fenêtres PWM et du duty cycle PID du 20 décembre 2026 a montré que ce biais réduit la précision et la réserve de puissance sans améliorer la stabilité.

## Décision

Remplacer les seuils asymétriques de la fenêtre glissante par une bande symétrique de ±`sliding_band_s`, avec une valeur par défaut de 30 s :

- le déficit `u(t)P - t_on(t)` déclenche l'allumage lorsqu'il atteint `+band_s` et l'extinction lorsqu'il atteint `-band_s` ;
- les durées minimales ON et OFF de 60 s sont conservées ;
- lorsque le temps OFF cible `P - uP` est inférieur au minimum d'extinction, la cible est portée à `P` pour maintenir le radiateur allumé en continu à forte demande ;
- `sliding_band_s` est réglable entre 5 et 120 s par configuration, API `/api/control` et UI, avec repli à 30 s pour les réglages persistés anciens ;
- la période PWM de 15 min et les gains PID ne changent pas.

Cette décision remplace l'algorithme de seuils de l'ADR-0014 tout en conservant le mode glissant et le mode fixe.

## Conséquences

### Positives

- Suppression du plafond de puissance à environ 93,9 % et du biais de sous-livraison.
- IAE nominale réduite de 54,9 à 52,9 °C·min et établissement robuste maximal réduit de 143,8 à 137,4 min dans les simulations de référence.
- Même nombre nominal de commutations à bande 30 s.
- Comportement à 100 % continu et indépendance de phase conservés.

### Négatives et risques

- Une bande plus étroite augmente la précision mais aussi le nombre de commutations et le trafic RF.
- Le réglage ajoute un paramètre à documenter et à tester sur le matériel réel.
- Les réglages persistés sans ce champ doivent retomber sur la valeur par défaut de 30 s.

## Alternatives considérées

- **Conserver les seuils asymétriques** : rejeté, biais de duty et plafond de puissance documentés par les essais.
- **Fenêtre fixe de 10 min** : rejeté, plus sensible à la phase des perturbations et à la quantification DHT11.
- **Modulation delta-sigma à 60 s** : rejetée, 56 commutations par heure et environ 237 émissions RF par heure.
- **Fenêtre exponentielle** : rejetée en l'état, bande morte sous 15 % de duty et écrêtage dès 90 %.
