# Collecteur réseau — protocole 2, 16 décembre 2026

Cette extension poursuit la PR #30. Le rapport `COLLECTOR_VALIDATION_20261216.md`
décrit uniquement le cycle cache antérieur et reste inchangé. Les résultats réseau
observés sont consignés séparément dans `COLLECTOR_NETWORK_VALIDATION_20261216.md`.

## Transport et interfaces

`LiveCollector` réutilise la file SQLite, les caches, les contrôles de pagination,
le décodeur et les snapshots du collecteur existant. Un seul détenteur de
`collector.lock` peut réserver ou émettre un RPC. Les autres processus soumettent des
requêtes ou lisent les snapshots. Aucun endpoint de transaction/signature financière.

SAR conserve ses fonctions `rpc.call`, ses caches, ses budgets mission/étape/lane,
son registre DuckDB et ses circuits de pause. Son ancien `_request` est remplacé
par une soumission à la file et une attente bornée. Le serveur SAR valide chaque
tentative via son endpoint local authentifié `/collector`. Les tickets expirent
avec le demandeur et ne survivent pas à un redémarrage SAR. Une réservation SAR
est une vue mission de la même tentative, pas une deuxième dépense fournisseur.
Les tâches restent parallèles; le transport réseau devient séquentiel.

Chaque tentative écrit son intention durable avant le compteur canonique, puis
son heure de départ et sa réponse brute horodatée. Le corps reçu exact est conservé
avec SHA-256 dans une enveloppe gzip privée. Le reçu est durable avant normalisation;
la page, son checkpoint et les demandes enfants se valident ensemble. Une reprise
réutilise le reçu. Un arrêt après émission sans reçu conserve une consommation
inconnue et peut nécessiter un nouvel appel, lui-même réservé.

L'échéance monotone de 30 secondes est commune aux retries et callbacks d'un lot.
Chaque HTTP tourne dans un enfant tué par le parent à cette échéance, y compris
pendant DNS ou lecture bloquée. Les secrets passent par un pipe, jamais argv.
La limite de lot ne prétend pas borner le temps d'écriture du snapshot.

## Unités et autorisation

Le fichier canonique est `~/.local/state/forensics_v2/hot/checkpoints/credits`,
verrouillé par son frère stable `credits.lock` (`sibling-v1`). Il ne revient jamais
à zéro. Son total historique n'est pas assimilé à la facture du mois courant.
Le nouveau registre conserve séparément réservations conservatrices, tentatives,
réponses, estimation facturable et consommation observée par l'API fournisseur.
Les réservations interrompues ne sont pas remboursées automatiquement.

`~/.config/forensics_v2/rpc-budget.json` version 2 exige une preuve fournisseur,
un plan gratuit, une période valide, un compteur initial rapproché, les attestations
de drainage/migration et deux plafonds globaux: au plus 2 500 tentatives et 2 500
crédits réservés par jour UTC. Le plafond historique de 300 000 n'est pas réutilisé.
L’arriéré sans ticket SAR ni priorité est limité à 500 crédits réservés par jour,
à l’intérieur du plafond global, pour laisser une place à la récurrence. Les tickets
SAR puis les demandes récentes passent avant cet arriéré. Tous utilisent le même
registre et le même compteur. Les clients FV2 version 1 refusent cette configuration; ils doivent utiliser la file.

La tarification consultée le 16 décembre est: RPC standard/archival 1 crédit;
`getTransactionsForAddress` signatures 10; full 10 par centaine retournée, minimum
10. La réservation full utilise la limite demandée. Les erreurs gTFA sont annoncées
gratuites; les transports interrompus restent inconnus. Source:
https://www.helius.dev/docs/billing/credits . Ne pas appliquer ces tarifs
rétroactivement aux anciens registres sans preuve de leur période.

Le service rapproche l'API d'usage toutes les heures, sans jamais augmenter le
reste autorisé. Une panne d'API est visible et réessayée après cinq minutes;
la preuve expire après 24 heures. Le changement de jour UTC est automatique et
n'efface aucun compteur. Le changement de période fournisseur bloque explicitement
jusqu'à un nouveau rapprochement; il ne crée pas une nouvelle autorisation.

## Déploiement et exploitation

L'installateur `python -m forensics_v2.install_sar_bridge RUNTIME` montre le patch
sur les trois fichiers SAR inspectés. `--apply --backup NOUVEAU_DOSSIER_PRIVE`
refuse toute autre empreinte et sauvegarde les originaux. Il n'arrête ni ne démarre
un service et n'active aucun indicateur. Avant application: pause MANUAL, drainage,
arrêt launchd de SAR, vérification des processus et anciens verrous, sauvegarde
DB/WAL/configurations. Conserver les anciens fichiers et leurs empreintes.

Le déploiement privé copie le code du commit contrôlé sous
`~/.local/lib/solana-collector/releases/SHA`, avec `DEPLOYMENT.json` vérifié au démarrage.
SAR reçoit ce chemin dans PYTHONPATH et le droit d'écriture au seul état du collecteur.
Le transport réseau de l'ancien helper `solana-launch-audit-20261130/code/hrpc.py`
est bloqué après la lecture de cache. Ne pas modifier les autres automatisations.
Activer les attestations seulement après constat du drainage et réponse du SAR migré.

Le LaunchAgent `com.benjamin.solana-collector` exécute `forensics_v2.collector_service`.
Une récurrence toutes les cinq minutes demande une petite fenêtre récente finalisée
sur un wallet déjà sourcé; une page de cinq signatures (couverture potentiellement partielle), récupération des transactions
dans la fenêtre. Chaque lot réserve au plus six tentatives. Les déclenchements et
la prochaine échéance sont transactionnels et survivent au redémarrage. Un arrêt
long crée un trou de couverture explicite. Une réponse vide n'établit pas l'inactivité.

État: `~/.local/state/solana-collector/service.json`, `heartbeat.json`, SQLite et
snapshots. Arrêt durable (pas de suppression de données):

```sh
touch ~/.local/state/solana-collector/STOP
launchctl bootout gui/$(id -u)/com.benjamin.solana-collector
```

La reprise exige de retirer STOP et de recharger le plist contrôlé. Ne pas remettre
le compteur à zéro. Le service possède une limite de 512 Mio pour son état et un
plancher disque de 13,5 Go; il bloque les admissions au seuil, sans purger les preuves.
L'épuisement du stockage demande une décision d'archivage, jamais une suppression
implicite. Le transport direct SAR ne sert pas de secours.

## Choix externes et provenance

| Problème | Référence | Licence au SHA | Décision/coût | Risque et mesure |
|---|---|---|---|---|
| Identité du verrou | filelock, registre antérieur | MIT | Comparer; fcntl existant, zéro dépendance | Second worker et reprise testés |
| Transport Solana | solana-py, registre antérieur | MIT | Comparer; conserver décodeur et caches | Un seul transport, échéance dure testée |
| Quota par projet | helius-sdk `14f2b37` admin/getProjectUsage | MIT | API de référence seulement; stdlib | Deux clés ne doublent pas le quota; refresh ne l'augmente pas |

Registres: `COLLECTOR_PROVENANCE.json` et `COLLECTOR_NETWORK_PROVENANCE.json`.
Les fichiers, tests, licences et scripts du SDK ont été lus au SHA exact. Node >=20,
Solana Kit et le script prepare/build n'apportent rien à cette intégration Python:
aucune installation, exécution de script amont ou copie de code amont.

## Résistance à l'arrêt brutal du parent

Depuis le correctif `52e8579`, le processus HTTP hérite du même descripteur de
`collector.lock`. Si le worker meurt, ce verrou reste détenu jusqu'à la terminaison
de l'enfant. Une alarme propre à l'enfant borne aussi cet état orphelin. Le lancement
de deux workers ne peut ainsi chevaucher un ancien appel encore vivant. Le test
local tue effectivement le parent; il ne dépend pas du nettoyage de launchd.
