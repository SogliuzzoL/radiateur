# Plan de tests et calibration

Ce document liste les vérifications à faire sur le thermostat et les résultats obtenus. Les valeurs personnelles (IP, MAC, codes RF) ne sont jamais incluses ici.

## Checklist

| # | Sujet | Vérification | Statut | Résultat |
| --- | --- | --- | --- | --- |
| 1 | Configuration | Validation TOML, bornes, MAC/IP, codes RF distincts | OK | `tests/test_config.py` verts |
| 2 | Modes et priorités | Vacances > absent > sommeil > présent, hystérésis, consignes | OK | `tests/test_engine.py` et `tests/test_api.py` verts |
| 3 | Présence Wi-Fi | Absent par défaut au démarrage, délai de grâce 300 s, retour immédiat, MAC fiable | OK | `tests/test_presence.py` verts ; test réel : `arping` ciblé ~3 s max et repli `arp-scan` ; téléphone en veille Wi-Fi Android répond par intermittence, d'où le ciblage IP + repli |
| 4 | Supervision RF | Renvoi ON si pas de hausse ≥ 0,5 °C en 15 min ; renvoi OFF si hausse ou température anormalement haute ; événements | OK | Tests verts ; observation réelle : ON non confirmé à 15 min → renvoi automatique, puis confirmation à +0,5 °C ; un OFF manqué a motivé la surveillance continue du OFF |
| 5 | Sécurités | Extinction au démarrage, défaut capteur, surchauffe ≥ 28 °C, durée max 4 h, réarmement | OK | Tests unitaires verts ; redémarrages réels ont bien envoyé `startup_off` |
| 6 | Persistance et redémarrage | Réglages, consignes, mode contrôleur et historique conservés | OK | Tests verts ; redémarrages réels contrôlés |
| 7 | API, UI et historique | Endpoints, statut, graphiques, validation des requêtes | OK | 63 tests verts, `node --check` OK, vérifications HTTP réelles |
| 8 | Fenêtre PWM fixe vs glissante | Suivi du duty et réactivité aux changements | OK | Voir tableau ci-dessous |
| 9 | Calibration PID réelle | Kp, Ki, Kd, période 15 min / 1 h, fenêtre fixe vs glissante sur radiateur à huile | EN COURS | Test en cours sur la Pi, consignes 19/15/17 °C |
| 10 | Confidentialité du dépôt public | Aucune IP, MAC, domaine, code RF réel ou secret dans l'historique | OK | Recherche sur tout l'historique Git : 0 occurrence |

## Comparaison fenêtre fixe et fenêtre glissante (simulation)

Simulation déterministe des ordonnanceurs avec période de 900 s, impulsion minimale 60 s, pas de 1 s.

| Scénario | Fenêtre fixe | Fenêtre glissante |
| --- | --- | --- |
| Duty constant 0,2 pendant 3 h — moyenne obtenue | 0,200 | 0,200 |
| Duty constant 0,2 pendant 3 h — commutations | 25 | 24 |
| Échelon 0,2 → 0,6 à t = 20 min — temps pour que la moyenne glissante 900 s atteigne 0,4 | 959 s | 179 s |
| Échelon 0,2 → 0,6 — commutations sur 3 h | 25 | 45 |

Conclusion : les deux modes tiennent la même moyenne ; la fenêtre glissante réagit beaucoup plus vite aux changements de duty (pas d'attente de frontière de période) au prix de plus de commutations lors des transitions. Pour un radiateur à huile, un compromis raisonnable est de commencer par la fenêtre glissante sur une période de 15 min ou 1 h et de surveiller la fréquence réelle des trames RF. Les deux modes restent sélectionnables dans l'UI.

## Calibration thermique en cours

- Radiateur à huile, forte inertie ; capteur DHT11 proche du sol (isolé par une enveloppe).
- Constat initial en hystérésis : montée d'environ 17,8 °C à 19,0 °C en ~53 min sous chauffe.
- Réglage PID de départ testé : Kp 0.4, Ki 0.003/min, Kd 0, période 15 min, fenêtre fixe.
- Critères de validation prod : pas de dépassement durable, température maintenue autour de la consigne, pas de renvois RF en boucle, aucun verrou de sécurité, présence stable.
