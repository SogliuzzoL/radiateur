# ADR-0006 : Détection de présence par adresse MAC Wi-Fi

- **Statut** : Accepté
- **Date** : 2026-12-17
- **Décideurs** : SogliuzzoL

## Contexte

Le radiateur doit passer en mode absent quand le propriétaire quitte le logement et revenir en mode présent à son retour. La géolocalisation mobile impose une application, des comptes ou un service externe. Le téléphone cible est un Android dont le Wi-Fi reste actif en veille. Le propriétaire préfère une détection simple par identification de l'adresse MAC du téléphone sur le réseau local.

## Décision

- Détecter la présence en recherchant l'**adresse MAC du téléphone** sur le réseau local Wi-Fi, indépendamment de son adresse IP.
- La Pi effectue une détection périodique par balayage du voisinage réseau (ARP/ICMP) ou table de voisins ; l'implémentation exacte est un détail interne testable.
- **Absent** après un délai de confirmation configurable, par défaut **5 minutes** sans détection.
- **Présent** dès la première détection du téléphone.
- L'adresse MAC et les paramètres réseau restent dans la configuration locale ignorée par Git.
- Un forçage manuel présent/absent dans l'UI sert de secours.
- Pas de géolocalisation mobile ni d'application dédiée dans cette version.

## Conséquences

### Positives

- Aucune application supplémentaire ni dépendance Internet.
- Indépendant des changements d'adresse IP grâce à l'identification par MAC.
- Comportement simple à comprendre et à tester.

### Négatives et risques

- Si le téléphone coupe son Wi-Fi ou utilise une MAC aléatoire instable, la détection peut échouer ; il faudra vérifier la configuration Wi-Fi du téléphone et fixer la MAC si nécessaire.
- Un balayage périodique ajoute un peu de trafic local ; la fréquence doit rester raisonnable.
- La présence Wi-Fi ne détecte pas un départ sans téléphone.

## Alternatives considérées

- **Géolocalisation** : précise même hors Wi-Fi mais nécessite une application, des permissions et une dépendance externe.
- **Ping d'une IP fixe** : plus simple mais dépend d'une réservation DHCP et ne tire pas parti de la MAC.
- **Capteur de mouvement** : détecte la présence mais pas l'absence prolongée de manière fiable.
