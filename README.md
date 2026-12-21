# Radiateur

Thermostat local pour radiateur piloté en RF 433 MHz sur Raspberry Pi, avec détection de présence Wi-Fi, modes vacances/sommeil/absent et interface web locale.

## Fonctionnalités

- Régulation de la température avec le DHT11 (médiane glissante, offset), au choix par hystérésis ou par PID à sortie en duty cycle/PWM lente (période 15 min ou 1 h, fenêtre fixe ou glissante à seuils symétriques ±30 s réglables, Kp/Ki/Kd réglables dans l'UI).
- Modes avec priorités : vacances (arrêt), absent (15 °C par défaut), sommeil (18 °C par défaut, plages horaires), présent (21 °C par défaut).
- Détection de présence du téléphone par adresse MAC sur le Wi-Fi local, délai de confirmation configurable ; sans téléphone détecté au démarrage, le mode absent est appliqué immédiatement (sécurité après coupure de courant).
- Sécurités : extinction au démarrage, coupure si capteur muet, protection surchauffe, verrou de durée maximale de chauffe réarmable.
- Supervision RF par la température et modèle thermique FOPDT : après un allumage, le signal ON est renvoyé si la température ne monte pas assez vite ; après un arrêt, le signal OFF est renvoyé si la température dépasse la baisse prédite par le modèle d'ordre 1, ce qui détecte les faux positifs de confirmation OFF. L'état de confirmation et le nombre de renvois sont affichés dans l'UI et les événements.
- Interface web locale responsive : bandeau d'état en langage clair, consignes, présence, sommeil, vacances, réglages PID/PWM repliables, statut RF et modèle thermique, graphiques 30 min / 1 h / 3 h / 6 h / 24 h / 7 j, événements filtres des renvois rapides.
- Historique SQLite local avec purge configurable.
- Service systemd fourni dans `deploy/radiateur.service`.

## Documentation

- `AGENTS.md` : règles pour les agents IA et contributeurs automatiques.
- `CONTRIBUTING.md` : workflow Gitflow, conventions de commit, processus de PR et de release.
- `docs/adr/` : décisions d'architecture (ADR-0001 à ADR-0016).
- `docs/legacy-context.md` : contexte sanitisé de l'ancien thermostat.
- `CHANGELOG.md`, `SECURITY.md`.

## Installation et développement

Prérequis : Python 3.11+, [uv](https://docs.astral.sh/uv/). Sur la Raspberry Pi, `arp-scan` et `arping` sont nécessaires pour la détection de présence (`arping` est utilisé en priorité sur l'IP configurée du téléphone, avec repli sur un balayage ARP complet).

```bash
uv sync
cp config.example.toml config.local.toml
# Éditer config.local.toml : adresse MAC du téléphone, codes RF réels, chemin de codesend, chemins locaux
RADIATEUR_CONFIG=config.local.toml uv run radiateur
```

L'interface est ensuite disponible sur le port configuré (8080 par défaut).

Tests et lint :

```bash
uv run pytest -q
uv run ruff check .
```

## Déploiement sur Raspberry Pi

Le service est prévu pour tourner sous un utilisateur système dédié `radiateur`, membre du groupe `gpio`, avec la capacité `CAP_NET_RAW` pour `arp-scan`. Les valeurs réelles restent dans `/etc/radiateur/config.toml` (jamais dans le dépôt).

1. Installer `uv`, `arp-scan` et l'extra matériel : `uv sync --extra hardware`.
2. Placer le code et l'environnement virtuel dans `/opt/radiateur`, le binaire `codesend` dans `/opt/radiateur/bin/codesend`.
3. Créer l'utilisateur `radiateur` (groupe `gpio`) et le dossier de données `/var/lib/radiateur`.
4. Copier la configuration réelle vers `/etc/radiateur/config.toml` en restreignant les permissions.
5. Installer `deploy/radiateur.service` dans `/etc/systemd/system/`, puis activer et démarrer le service.

## Licence

MIT, voir [LICENSE](LICENSE).
