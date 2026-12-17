# Plan de tests et calibration

Ce document liste les vérifications à faire sur le thermostat et les résultats obtenus. Les valeurs personnelles (IP, MAC, codes RF) ne sont jamais incluses ici.

## Checklist

| # | Sujet | Vérification | Statut | Résultat |
| --- | --- | --- | --- | --- |
| 1 | Configuration | Validation TOML, bornes, MAC/IP, codes RF distincts | OK | `tests/test_config.py` verts |
| 2 | Modes et priorités | Vacances > absent > sommeil > présent, hystérésis, consignes | OK | `tests/test_engine.py` et `tests/test_api.py` verts |
| 3 | Présence Wi-Fi | Absent par défaut au démarrage, délai de grâce 300 s, retour immédiat, MAC fiable | OK | `tests/test_presence.py` verts ; test réel : `arping` ciblé ~3 s max et repli `arp-scan` ; téléphone en veille Wi-Fi Android répond par intermittence, d'où le ciblage IP + repli |
| 4 | Supervision RF | Renvoi ON si pas de hausse ≥ 0,5 °C en 15 min ; renvoi OFF si hausse ou température anormalement haute ; renvois rapides (20 s × 3) pour les impulsions courtes | OK | Tests verts ; observation réelle : ON non confirmé à 15 min → renvoi automatique, puis confirmation à +0,5 °C ; validation physique v0.5.2 : ON reçu après renvoi rapide 1/3, puis OFF reçu et prise confirmée OFF par l'utilisateur |
| 5 | Sécurités | Extinction au démarrage, défaut capteur, surchauffe ≥ 28 °C, durée max 4 h, réarmement | OK | Tests unitaires verts ; redémarrages réels ont bien envoyé `startup_off` |
| 6 | Persistance et redémarrage | Réglages, consignes, mode contrôleur et historique conservés | OK | Tests verts ; redémarrages réels contrôlés |
| 7 | API, UI et historique | Endpoints, statut, graphiques, validation des requêtes | OK | 63 tests verts, `node --check` OK, vérifications HTTP réelles |
| 8 | Fenêtre PWM fixe vs glissante | Suivi du duty et réactivité aux changements | OK | Simulation et test réel : voir ci-dessous ; durée ON mesurée conforme à la cible pour les deux modes |
| 9 | Calibration PID | Kp 0.4, Ki 0.003/min, Kd 0, période 15 min, fenêtre glissante retenue | OK | Test réel : duty 12,2 %, ON 109 s pour 108–109,5 s prévus dans les deux modes, retour à 19 °C sans chauffe parasite, prise bien OFF confirmée ; surveillance thermique longue à poursuivre en usage réel |
| 10 | Confidentialité du dépôt public | Aucune IP, MAC, domaine, code RF réel ou secret dans l'historique | OK | Recherche sur tout l'historique Git : 0 occurrence |

## Comparaison fenêtre fixe et fenêtre glissante (simulation)

Simulation déterministe des ordonnanceurs avec période de 900 s, impulsion minimale 60 s, pas de 1 s.

| Scénario | Fenêtre fixe | Fenêtre glissante |
| --- | --- | --- |
| Duty constant 0,2 pendant 3 h — moyenne obtenue | 0,200 | 0,200 |
| Duty constant 0,2 pendant 3 h — commutations | 25 | 24 |
| Échelon 0,2 → 0,6 à t = 20 min — temps pour que la moyenne glissante 900 s atteigne 0,4 | 959 s | 179 s |
| Échelon 0,2 → 0,6 — commutations sur 3 h | 25 | 45 |

Conclusion : les deux modes tiennent la même moyenne ; la fenêtre glissante réagit beaucoup plus vite aux changements de duty (pas d'attente de frontière de période) au prix de plus de commutations lors des transitions. Pour un radiateur à huile, la fenêtre glissante sur une période de 15 min (ou 1 h si l'on veut espacer les cycles) est retenue pour les essais, avec surveillance de la fréquence réelle des trames RF. Les deux modes restent sélectionnables dans l'UI.

## Test réel des deux fenêtres

Conditions : consigne temporairement portée à 19,3 °C pour obtenir un duty d'environ 12 %, puis retour à 19 °C.

| Fenêtre | Duty calculé | ON prévu | Durée ON mesurée | Résultat |
| --- | --- | --- | --- | --- |
| Fixe, période 15 min | 12,16 % | 108,0 s | 109,0 s | OK |
| Glissante, période 15 min | 12,16 % | 109,5 s | 109,0 s | OK |

Après le test, la consigne a été remise à 19 °C, le radiateur est resté éteint et la prise physique a été confirmée OFF. Les durées mesurées correspondent aux cibles, ce qui valide l'intégration PID → ordonnanceur PWM → trame RF.

## Calibration thermique

- Radiateur à huile, forte inertie ; capteur DHT11 proche du sol (isolé par une enveloppe).
- Constat initial en hystérésis : montée d'environ 17,8 °C à 19,0 °C en ~53 min sous chauffe.
- Réglage PID retenu : Kp 0.4, Ki 0.003/min, Kd 0, période 15 min, fenêtre glissante.
- Critères de validation prod : pas de dépassement durable, température maintenue autour de la consigne, pas de renvois RF en boucle, aucun verrou de sécurité, présence stable.
- La réponse thermique longue reste à surveiller en usage réel ; les sécurités et la supervision RF restent actives pendant cette observation.


## Validation RF physique v0.5.2

- Consigne temporairement portée à 19,8 °C avec le PID en fenêtre glissante : commande ON envoyée, renvoi rapide 1/3 émis à +20 s, prise physiquement allumée (confirmé par l'utilisateur).
- Consigne restaurée à 19,0 °C : commande OFF envoyée, prise physiquement éteinte (confirmé par l'utilisateur).
- Les renvois rapides couvrent les impulsions PWM courtes qui se terminent avant la fenêtre de confirmation thermique de 15 min.
