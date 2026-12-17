# Politique de sécurité et de confidentialité

## Signaler une vulnérabilité

Ne pas ouvrir d'issue publique pour une vulnérabilité. Utiliser les signalements privés GitHub (onglet Security) pour transmettre une description du problème et les étapes de reproduction.

## Secrets

- Aucun secret, token, mot de passe ou clé privée ne doit être présent dans le dépôt. Les secrets sont fournis par variables d'environnement ou fichiers locaux ignorés.
- Les services exposés sur le réseau local ne doivent pas utiliser de serveur de développement ni accepter d'entrées non validées.
- Toute dépendance ajoutée doit être maintenue, de licence compatible et justifiée.

## Données personnelles et dépôt public

Ce dépôt est public. Ne pas y publier d'information personnelle ou d'infrastructure privée : adresses IP réelles, noms de machines ou de nœuds, domaines personnels, e-mails, numéros, adresses MAC, identifiants d'appareils, chemins avec nom d'utilisateur, localisation, habitudes de présence ou de sommeil, codes RF réels. Utiliser des valeurs fictives de documentation (`192.0.2.10`, `example.com`, `phone.local`) et garder les valeurs réelles dans une configuration locale ignorée par Git. En cas de fuite, retirer la donnée, faire tourner les secrets éventuellement exposés et prévenir le propriétaire.
