# ADR-0012 : Absence par défaut au démarrage et surveillance continue du OFF

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Lors d'une coupure de courant ou d'un redémarrage, le thermostat ne connaît pas encore la présence du téléphone. Considérer la présence par défaut pendant le délai de grâce faisait chauffer le radiateur inutilement si le téléphone était absent. Par ailleurs, une trame OFF manquée par la prise à cause de l'antenne faible pouvait laisser le radiateur allumé : la première confirmation OFF après la fenêtre pouvait être trop optimiste avec l'inertie thermique du capteur.

## Décision

- La détection de présence démarre en état **absent**. Le thermostat n'entre en mode présent qu'après avoir réellement vu la MAC du téléphone sur le réseau.
- Sans détection au démarrage, le service passe en mode absent (consigne minimale de 15 °C) et n'envoie aucune trame ON au-dessus de cette consigne.
- La surveillance du OFF ne s'arrête pas définitivement à la première confirmation : après la fenêtre de confirmation, si la température dépasse encore la référence de `confirmation_delta_c`, la trame OFF est renvoyée même si la commande avait été confirmée auparavant, et la référence est réinitialisée.

## Conséquences

### Positives

- Aucune chauffe intempestive après une coupure de courant lorsque le téléphone est absent.
- Un OFF manqué est renvoyé dès que la température montre que le radiateur chauffe encore anormalement.
- Le comportement par défaut est sûr et prévisible.

### Négatives et risques

- Si le téléphone est présent mais que le scan Wi-Fi échoue au démarrage, le thermostat reste en mode absent jusqu'à la première détection réussie ; l'utilisateur peut forcer « Présent » dans l'UI ou vérifier le scan.
- Des renvois OFF supplémentaires sont possibles si une autre source de chaleur fait monter la température ; ils sont sans danger pour la prise.

## Alternatives considérées

- **Présence par défaut au démarrage** : rejetée, elle provoque une chauffe inutile après reboot.
- **Confirmation OFF définitive** : rejetée, elle peut manquer un signal OFF perdu avec une inertie thermique importante.
