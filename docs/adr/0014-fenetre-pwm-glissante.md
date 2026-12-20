# ADR-0014 : Fenêtre PWM glissante en complément de la fenêtre fixe

- **Statut** : Remplacée par ADR-0015
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

La première version du PID découpait le temps en fenêtres fixes : au début de chaque période, le duty `u(t)` est figé et le radiateur est allumé pendant `u × période`. Avec une période de 15 min ou 1 h, un changement de duty en cours de période n'est pris en compte qu'à la frontière suivante ; le profil de chauffe dépend aussi de la phase de la fenêtre.

Le propriétaire souhaite pouvoir comparer cette approche à une **fenêtre flottante** (glissante), qui suive le duty sur une fenêtre roulante sans frontière fixe.

## Décision

Ajouter un ordonnanceur `SlidingWindowPwmScheduler` sélectionnable via `pwm_mode = "sliding"` (configuration, API `/api/control`, UI), tout en conservant le mode `fixed` par défaut :

- La fenêtre glissante de durée `period_s` contient l'historique des intervalles de chauffe récents.
- À chaque évaluation, le moteur calcule le temps de chauffe cumulé sur les `period_s` dernières secondes et le compare à la cible `u(t) × period_s`.
- Le radiateur est allumé si le déficit de chauffe atteint au moins `min_pulse_s` (60 s) et que le temps OFF minimal est écoulé ; il est éteint dès que la cible est atteinte dans la fenêtre (avec durée ON minimale de 60 s).
- Les impulsions trop courtes sont donc naturellement évitées, et les blocs ON/OFF s'adaptent continuellement aux variations de `u(t)` sans attendre une frontière de période.
- Un changement de consigne, de mode, de contrôleur, de période, de type de fenêtre ou une sortie de sécurité réinitialise l'historique de la fenêtre.

## Conséquences

### Positives

- Meilleure réactivité aux changements de duty et de consigne : pas d'attente jusqu'à la fin d'une période fixe.
- La moyenne glissante du temps ON suit `u(t)` sur la fenêtre demandée.
- Comparaison directe possible entre les deux modes dans l'UI, sans redéploiement.

### Négatives et risques

- Les instants de commutation sont moins prévisibles que des fenêtres fixes alignées ; le nombre de commutations dépend du duty et de la fenêtre.
- Légère complexité supplémentaire dans le moteur et les tests.

## Alternatives considérées

- **Remplacer la fenêtre fixe** : rejeté, on veut pouvoir comparer les deux et revenir au comportement précédent.
- **Fenêtre flottante par simple décalage de phase** : revient au même comportement que la fenêtre fixe libre ; peu d'intérêt.
- **Modulation continue de puissance** : impossible avec la prise RF tout-ou-rien.
