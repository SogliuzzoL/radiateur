# ADR-0007 : Modes, consignes et priorités

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le radiateur électrique chauffe à 100 % lorsque la prise radio est allumée et ne possède pas de régulation fine. Le propriétaire veut une consigne confort, une température minimale en absence, un mode vacances et un mode sommeil, sans réglage manuel quotidien. La détection du sommeil par montre connectée est reportée à plus tard.

## Décision

Le thermostat expose des modes avec les consignes par défaut suivantes, toutes ajustables dans l'UI et persistées en base :

| Situation | Comportement par défaut |
| --- | --- |
| Présent | **21 °C** |
| Absent | **15 °C** (température minimale maintenue) |
| Sommeil | **18 °C** |
| Vacances | **Arrêt du radiateur** (consigne Off) |

Ordre de priorité, du plus prioritaire au moins prioritaire :

1. **Vacances** : activation manuelle dans l'UI, avec date de fin optionnelle ; le radiateur est coupé.
2. **Absent** : absence confirmée par la détection de présence ; consigne absente.
3. **Sommeil** : actif pendant des plages horaires configurables (par exemple 23h–07h), uniquement quand le propriétaire est présent ; bouton manuel possible dans l'UI.
4. **Présent** : consigne de confort.

Le mode sommeil est piloté par des **plages horaires** dans cette version. La détection par montre connectée est hors périmètre pour le moment ; un point d'API local pourra être ajouté plus tard sans remettre en cause le modèle.

## Conséquences

### Positives

- Règles explicites et prévisibles, faciles à tester.
- Aucune dépendance à une montre ou à une application mobile.
- Toutes les valeurs sont ajustables sans redéploiement.

### Négatives et risques

- Les plages horaires ne suivent pas les variations réelles du sommeil ; l'utilisateur devra les ajuster ou actionner le mode manuel.
- Une fausse absence fait baisser la consigne à 15 °C, ce qui est sans danger mais peut réduire le confort ; le délai de confirmation limite ce cas.

## Alternatives considérées

- **Détection du sommeil par montre** : reportée car elle nécessite une automatisation côté téléphone et une intégration supplémentaire.
- **Consigne unique** : trop limitée pour l'absence et la nuit.
- **Vacances à température hors gel** : le propriétaire a demandé un arrêt complet en vacances.
