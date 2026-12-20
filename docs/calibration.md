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

## Vérification du 2026-12-19 (48 h de fonctionnement)

- Service : actif, aucun redémarrage depuis le 18/12 00:26, aucune erreur récente (seule erreur : ancien timeout RF du 17/12 20:19 avant les correctifs), disque 55 %, base ~700 Ko (4 789 mesures, 1 284 événements).
- Sécurités : aucun défaut capteur en fonctionnement, aucune surchauffe, aucun verrou de durée maximale ; 8 mesures nulles uniquement au tout premier démarrage avant la première lecture DHT11 valide.
- Présence : détectée en continu en journée ; une micro-perte de 13 min pendant le sommeil (01:37–01:50) et des périodes absentes compatibles avec les sorties. Veille Wi-Fi du téléphone à garder en tête.
- Horaires : passage automatique en sommeil à 00:30 et retour présent à 09:30 respectés les deux nuits ; consigne sommeil 17 °C jamais atteinte (aucune chauffe nocturne inutile).
- Hystérésis : cycle complet validé le 19/12 de 09:30 à 11:29, 18,2 °C → 19,5 °C avec coupure à 19,5 °C, puis refroidissement lent (19,2 °C à 13:13). Le radiateur à huile + capteur au sol donne une inertie très forte (~0,65 °C/h en chauffe continue, refroidissement très lent).
- RF : aucun échec définitif ; 117 renvois enregistrés sur la période, ON confirmé à +0,5 °C après plusieurs renvois, OFF confirmé. La liaison reste faible ; placer/mieux déployer l'antenne est recommandé, le logiciel compense par renvois rapides et rafraîchissement toutes les 5 min.
- PID (actif jusqu'au 19/12 00:00 puis repassé en hystérésis) : la régulation restait sous la consigne (18,4–18,8 °C pour 19 °C visés) avec Kp 0,4 / Ki 0,003 / Kd 0, période 15 min et fenêtre glissante ; impulsions d'environ 3 min toutes les 15 min, soit ~20 % de duty insuffisant face aux pertes. Réglage à rendre plus réactif avant un usage prod en PID : par exemple Kp 0,8–1,0 et Ki 0,005–0,01/min, Kd 0, à valider sur cycle complet ; l'hystérésis reste le mode sûr actuel.
- Courbe d'humidité : 81–93 % selon les heures, variation faible et non monotone avec la chauffe ; pas un signal fiable de confirmation RF ici.

## Vérification et décision du 2026-12-20

- Données 48 h : 5 614 mesures, températures 18,0–20,0 °C (moyenne 18,77 °C), humidité 77–87 %, service actif sans erreur, un seul échantillon capteur non valide au démarrage.
- Cycle hystérésis validé : 10:15:07 → 11:37:48, 18,8 → 20,0 °C pour une consigne de 19,5 °C, coupure au seuil haut ; refroidissement lent ensuite, aucune surchauffe.
- Sommeil 00:30–09:30 et absence 15 °C respectés ; aucune chauffe nocturne inutile (température toujours au-dessus de 17/18,5 °C).
- Présence : perte ponctuelle de 30 s pendant le sommeil, sinon cohérente avec les sorties/retours.
- RF : 3 renvois rapides + renvois thermiques ont permis la confirmation ON et OFF ; un rafraîchissement d'état toutes les 5 min assure la resynchronisation (281 rafraîchissements silencieux en 24 h, aucun `rf_error`).
- Décision PID : les anciens gains Kp 0,4 / Ki 0,003 sous-chauffaient. Nouveaux réglages retenus : **Kp 0,8 / Ki 0,004/min / Kd 0**, période 15 min, fenêtre glissante, PID activé.
- Test réel du nouveau PID le 20/12 : échelon temporaire de consigne à 20,2 °C → duty 0,24, impulsion ON mesurée 220 s pour 216 s prévus, coupure propre, puis retour à la consigne 19,5 °C avec radiateur maintenu OFF. Conforme, aucun incident.
- Réglages locaux figés : présent 19,5 °C, absent 15 °C, sommeil 18,5 °C (00:30–09:30), PID Kp 0,8/Ki 0,004/Kd 0, période 15 min, fenêtre glissante.

## Identification formelle et synthèse PID (2026-12-20)

Un essai dédié après déplacement du capteur (1 h ON à 100 %, 1 h OFF) a permis d'ajuster des modèles d'ordre 1, 2 et 3 avec retard. Le FOPDT retenu donne K = 1,974 °C, τ = 68,0 min, θ = 12,0 min, avec un RMSE de 0,054 °C (sous la résolution du DHT11) ; les ordres 2 et 3 n'apportent pas d'amélioration significative. La synthèse SIMC (τc = 24 min) fournit les gains calculés **Kp = 0,957, Ki = 0,0141 min⁻¹, Kd = 0**, période 15 min, fenêtre glissante. En simulation, ce réglage porte le temps d'établissement de 506 min (ancien réglage empirique) à 104 min, avec un dépassement de 3,2 %, une marge de phase de 70,9° et une marge de gain de 13,4 dB. Le test embarqué du 20/12 à 14:17:48 a confirmé le duty calculé (0,1914 pour une erreur de 0,2 °C) et la chaîne PID–PWM–RF ; les gains sont actifs sur la Pi. Rapport détaillé : `docs/report/rapport_pid.pdf`.

## Étude des fenêtres PWM et du duty cycle PID (2026-12-20)

Étude comparative des fenêtres fixe, glissante, symétrique, exponentielle, de la modulation delta-sigma et des régulations tout-ou-rien, avec recherche bibliographique, calculs de marge et d'ondulation, simulations sur les modèles identifiés et analyse des essais embarqués. Conclusion : conserver le PID à duty cycle avec une période de 15 min et remplacer l'ordonnanceur glissant asymétrique actuel par une fenêtre glissante à seuils symétriques ±30 s, avec impulsion minimale de 60 s. Cette variante supprime le biais de sous-livraison et le plafond à 93,9 % tout en réduisant l'IAE et améliorant la robustesse. La modification a été implémentée dans la version 0.6.0 et déployée sur la Raspberry Pi le 20 décembre 2026. Le service actif expose `sliding_band_s = 30.0` en mode glissant. Rapport détaillé : `docs/report/rapport_pwm.pdf`.
