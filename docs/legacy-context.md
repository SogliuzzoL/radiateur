# Contexte de l'ancien système

Ce document décrit l'existant tel qu'observé sur la Raspberry Pi le 17 décembre 2026. Il sert de référence factuelle pour discuter du nouveau projet. Il ne constitue pas une décision d'architecture : le nouveau système n'est pas obligé de reprendre ces choix. Les valeurs sensibles (adresses, domaines, identifiants et codes RF réels) sont volontairement omises de ce dépôt public.

## Matériel

- Raspberry Pi 3 Model B+ Rev 1.3, Raspberry Pi OS Bookworm (Debian 12, Python 3.11).
- Capteur DHT11 branché sur GPIO 4 (data).
- Émetteur RF 433 MHz branché sur wiringPi pin 0 (BCM GPIO 17, pin physique 11).
- Deux codes RF 32 bits distincts pour allumer et éteindre le radiateur. Les valeurs réelles sont hors dépôt et doivent être fournies par la configuration locale.

## Logiciel existant

- Ancien dépôt : <https://github.com/SogliuzzoL/Thermostat-Radiateur>.
- Dossier sur la Pi : `~/Documents/Thermostat-Radiateur`.
- Émetteur : binaire `codesend` compilé depuis 433Utils avec une modification pour envoyer sur 32 bits au lieu de 24.
- Service `thermostat.service`, actif, exécuté en root avec un environnement virtuel Python.
- Ancien prototype de lecture seule dans `~/Documents/radiateur/main.py`.

### Fonctionnement de `new.py`

- Serveur Flask de développement sur `0.0.0.0:5000`.
- Thread de lecture du DHT11 toutes les 15 secondes.
- Thermostat local en mode `auto` avec hystérésis de 1 °C et une consigne par défaut de 19 °C.
- Modes `auto`, `on`, `off`.
- Envoi de la trame RF dix fois à chaque bascule, via `os.system` et `sleep(0.2)`.
- API : `GET /data` renvoie température, humidité, état du radiateur, consigne et mode ; `POST /config` accepte `temp_consigne` et `mode`.
- État uniquement en mémoire, perdu au redémarrage.
- Le template `templates/index.html` est obsolète : il appelle `/set_temperature`, une route qui n'existe plus, et n'est jamais servi par `new.py`.

### Service `auto_temp.service`

- Installé mais inactif.
- Envoie la consigne à un endpoint HTTPS hébergé sur un domaine personnel pour alterner 21 °C le jour (9h à 23h) et 19 °C la nuit.
- Les domaines personnels utilisés pour l'API et Grafana renvoient une erreur Cloudflare 525.

### InfluxDB et Grafana

- Une ancienne version du code écrivait les mesures dans une instance InfluxDB locale (adresse privée non documentée), avec une organisation et un bucket dédiés.
- Le serveur InfluxDB ne répond plus sur son port au 17 décembre 2026.
- Le token InfluxDB était stocké en clair dans l'unité systemd. Il ne doit pas être repris dans le nouveau projet.
- Le tableau de bord Grafana était intégré via une iframe dans un fichier HTML obsolète.

## Problèmes constatés

- Service exécuté en root et Flask en serveur de développement.
- Token exposé dans une unité systemd.
- État volatil, pas de persistance ni de reprise propre au démarrage.
- Erreurs de lecture du DHT11 ignorées silencieusement.
- Dépendance à wiringPi et à un binaire compilé manuellement.
- Deux services qui se chevauchent, dont un inactif et cassé.
- Template HTML mort et intégrations externes hors service.
- Modification non commitée dans `new.py` (dix répétitions RF au lieu de trois) et fichier de test non suivi.
