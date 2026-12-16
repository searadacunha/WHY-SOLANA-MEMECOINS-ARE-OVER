# Mission 1 — validation réseau du 16 décembre 2026

Constat arrêté au **16 décembre 2026, 15:54:09 UTC**. Code exécuté:
`7e340b9a80b76c40efa27dd98158fa183044ad40`, suite de
`51b3feeb282f37c5a4f7eecdff82d4fce3f55b59`, branche
`validation/solana-infrastructure-m1-20261216`, PR #30. Le précédent rapport cache
reste inchangé. Aucun ordre financier, abonnement, envoi de message de test ou
publication d'adresse privée.

## État constaté

SAR et le collecteur sont déployés depuis la même copie privée du commit contrôlé,
avec manifeste d'empreintes vérifié. Le LaunchAgent du collecteur est vivant sous
launchd (PID 72096, parent 1 au contrôle), SAR est repris sans pause et sans mission
active au contrôle. Son compteur propre du jour reste à zéro: les cycles réseau
réels ci-dessous viennent de la file commune, pas d'une nouvelle mission SAR.
Le raccordement complet SAR a été exercé avec son vrai serveur local temporaire
et un fournisseur simulé. La production répond au nouveau point d'admission
avec le SHA attendu; aucun test de mission n'a alimenté la messagerie réelle.

Deux déclenchements distincts sont vérifiés: **15:49:02 UTC** et **15:54:03 UTC**,
séparés d'au moins 300 secondes. Le premier a été suivi d'un arrêt gracieux puis
d'un redémarrage: PID 71561 → 72096, échéance et compteur inchangés, aucun rejeu.
Un second worker réel a été refusé par `collector.lock`, sans dépense. La première
commande kickstart a précédé la fin effective de l'arrêt et n'a rien relancé;
un second kickstart, après constat « not running », a effectivement lancé le
nouveau PID. Une première tentative de bootstrap SAR a aussi précédé la fin de
son retrait launchd; elle a échoué et n'a pas été comptée comme un redémarrage.

La fréquence est cinq minutes, une page finalisée de cinq signatures et au plus
cinq transactions nouvelles par déclenchement. La prochaine échéance figure dans
`service.json`; le test n'a pas changé artificiellement l'horloge ni cette échéance.
Les jobs non terminés des autres missions restent dans la file.

## Inventaire, drainage et budgets

Inventoriés: SAR (quatre workers configurés, zéro actif avant migration), son
LaunchAgent, le workflow n8n d'admission/tick toutes les cinq minutes, la surveillance
des automatisations et la purge SAR. Ces deux derniers mécanismes peuvent reprendre
certaines pauses; la pause MANUAL de migration les excluait. Cron était vide.
Le helper historique `solana-launch-audit-20261130/code/hrpc.py` n'avait aucun
processus identifié. Aucun autre worker Solana actif ou mécanisme de relance RPC
n'a été trouvé dans le périmètre inspecté. Les services médias, candidatures,
Polymarket et sauvegarde n'ont pas été modifiés.

Avant mutation: sauvegardes privées avec manifeste et empreintes de DuckDB/WAL,
code, configurations, plists, compteurs et registres. Après pause et drainage,
arrêt de SAR, constat d'absence de processus et de détenteurs des anciens verrous,
application du patch contrôlé, démarrage puis vérification du point d'admission.
Les indicateurs de migration ont été activés après ces constats. Le compteur
canonique n'a jamais été remis à zéro. L'ancien helper conserve la lecture des
caches et refuse le réseau. Le client FV2 protocole 1 refuse la configuration
protocole 2. Ces refus ont été testés sur le Mac avec zéro RPC.

Le registre SAR sauvegardé contient 855 réservations du 30 novembre au 11 décembre,
dont 341 sans identifiant de tentative. Le registre historique contient 3 230
lignes réseau sans dates exploitables. Ces totaux ne sont ni additionnés à la
facture courante ni considérés comme une nouvelle autorisation. Le rapprochement
courant repose sur l'API authentifiée du projet Helius gratuit; deux clés reconnues
partagent le même quota. Détails de compte et réponses brutes restent privés.

Plafonds: 2 500 tentatives et 2 500 crédits réservés par jour UTC, dans le reste
vérifié de la période. L'arriéré sans priorité est désormais limité à 500 crédits
réservés, à l'intérieur de ce plafond global. Le premier lot FIFO avait déjà réservé
600 crédits pour six demandes historiques avant l'ajout de cette protection;
ces réservations restent conservées et bloquent tout nouvel arriéré aujourd'hui.
Les tickets SAR et les demandes récentes passent avant l'arriéré. Les journées
se distinguent dans le même registre; aucun fichier de compteur n'est réinitialisé.

## Mesures effectivement obtenues

| Mesure | Avant cette continuation | Constat actuel |
|---|---|---|
| Transport SAR | réseau direct, retries par endpoint | file unique, admission SAR par tentative |
| Borne réseau | timeout de socket, pas de borne commune aux retries | échéance monotone de 30 s; enfant HTTP tué au délai |
| Test de lecture bloquée | pas de preuve préalable équivalente | serveur local bloqué 2 s; délai demandé 0,3 s, retour vérifié <1,5 s |
| Compteur canonique | 139 222 historiques | 139 840 = historique + 618 réservations conservatrices |
| Tentatives réseau de cette continuation | 0 | 24/24 réponses OK, aucune erreur réseau observée |
| Facturation | non rapprochée | estimation 78 crédits; delta fournisseur 72 au contrôle immédiat, 6 en attente |
| Données réseau normalisées | 0 dans cette continuation | 13 transactions distinctes, finalisées |
| Cycle récent explicite | non exécuté | 6 RPC, 5 transactions, 3,038 s, pic RSS processus 32 505 856 octets |
| Reprise réelle du service | non exécutée | nouveau PID, compteur et prochain déclenchement conservés |
| État collecteur | cache seulement | 3 081 046 octets au contrôle, plafond 512 Mio |

Le premier lot a reçu six réponses gTFA vides de demandes historiques déjà présentes.
Il a réservé 600 crédits et estimé 60 crédits facturables (minimum gTFA). Il n'a
produit aucune transaction réseau. Deux pages de cinq signatures du premier wallet
testé étaient hors de la fenêtre récente: elles ne prouvent pas son inactivité.
Un second wallet, déjà référencé dans SAR, a fourni le cycle récent puis la récurrence.
Cette sélection est un contrôle d'infrastructure, pas une cohorte de recherche.

Les 13 transactions réseau couvrent les slots **482259423 à 482261495** et les
horodatages de bloc **15:46:02 à 15:53:32 UTC** le 16 décembre. Les réceptions réelles
sont enregistrées par source. La fenêtre demandée n'est pas garantie complète:
une seule page peut omettre des transactions. Le snapshot contient aussi des caches
historiques; son minimum/maximum global ne décrit donc pas la collecte récente.
Aucune absence, page vide ou tranche manquante n'est requalifiée en inactivité.

Snapshot vérifié: `m1-20261216T155403Z-5dd64acb`.
Empreinte manifeste: `73340c3c3b01b22abfd4b5ed610202048cbef0de5dfe912a592a6bbc6ce8679a`.
Empreinte manifeste des sources:
`cad7c9974233a128d6ec5d4ada6f128b064d81cbfe809ebbb88f0c62d0ae03d9`.
Les réponses brutes, leurs corps exacts et empreintes, les réservations, pages,
observations, checkpoints et snapshots ont été contrôlés. Le statut global reste
PARTIAL car la file contient des demandes en attente et l'historique est incomplet.

## Vérifications et reproduction

- **303 tests passés, 2 ignorés**, suite générale: les deux tests ignorés demandent
  des fichiers privés absents; ils ne constituent pas des succès.
- **55 tests collecteur**, inclus dans la suite générale, dont 26 pour le réseau:
  concurrence, second worker, arrêt réel d'un processus de test, réservation
  interrompue, reçus durables, interruption en milieu de page, retries, quotas,
  configuration invalide/expirée, jour UTC, disque, pagination et priorité.
- SAR temporaire: **15 + 18 + 12 tests passés**. Les 12 tests de parallélisme utilisent
  le collecteur simulé; l'ancienne attente de quatre RPC simultanés est remplacée
  par un RPC à la fois, avec conservation des dépendances et assertions de budget.
- Vrai serveur SAR temporaire → file → admission HTTP authentifiée → réponse simulée
  → snapshot → mission DONE_COMPLETED: vérifié, zéro RPC fournisseur pour ce test.
- Ruff: PASS. Dépendances des 67 modules `code/`: zéro import tiers non déclaré.
  Gardes de publication des commits de code: PASS, 37 README protégés conservés.

Commandes exécutées depuis le worktree (interpréteurs existants, aucune installation):

```sh
~/.local/share/forensics_v2/venv/bin/python -m pytest -q \
  --ignore=forensics_v2/private_trades --ignore=investigations/dark-maga \
  --ignore=investigations/dark-maga-archives \
  --ignore=investigations/dark-maga-history/objects
~/.local/share/forensics_v2/venv/bin/ruff check . \
  --extend-exclude investigations/dark-maga,investigations/dark-maga-archives,investigations/dark-maga-history/objects
~/.local/share/forensics_v2/venv/bin/python code/run_all.py --deps
python -m forensics_v2.collector verify CHEMIN_DU_SNAPSHOT
python forensics_v2/publication_guard.py --branch main --commit HEAD
python code/check_no_secrets.py --require-clean
```

Les scripts locaux `live_cycle.py`, `live_recent_service_wallet.py`,
`stage_integration.py`, `parallel_bridge.py` et `verify_recurrence.py`, leurs entrées,
logs et empreintes sont dans le checkpoint privé de continuation. Les premiers
lancements de tests ont échoué sur une configuration temporaire de mauvais expéditeur,
des chemins d'interpréteur/PYTHONPATH, puis la collecte pytest des copies privées;
ils ont été corrigés et les suites relancées. La première requête de rapport SQLite
utilisait une colonne inexistante: le cycle réseau avait réussi, son snapshot a été
conservé et vérifié séparément, sans le présenter comme le cycle récent demandé.

## Limites et prochaine priorité

Les PR #27 et #28 sont toujours ouvertes, non fusionnées, respectivement aux SHA
`4686709751db666562bf4e20186219b668761ecf` et
`2469815b52c27fe6e97e6f9d14350b8add99d87f`. Elles ont seulement été inspectées:
ni intégration ni validation fonctionnelle n'est revendiquée. Leurs anciens essais
de fusion textuelle ne changent pas ce statut. Les études gelées restent inchangées.

La collecte dépend du Mac réveillé, de la session launchd et du réseau. Elle se
bloque explicitement au plafond disque (13,5 Go libres) ou aux 512 Mio d'état;
aucune purge automatique des preuves. La preuve fournisseur est rafraîchie par le
service; un changement de période impose un rapprochement explicite. L'ancien
historique ne permet pas une comptabilité exhaustive par période. Un script ad hoc
non inventorié ne peut pas être déclaré neutralisé par cette inspection.

Prochaine priorité: contrôler le prochain déclenchement et rapprocher les six
crédits encore non reflétés par l'API, puis traiter l'arriéré sous sa part quotidienne
sans ouvrir un deuxième transport. Guide et commande d'arrêt: `COLLECTOR_NETWORK.md`.

## Rapprochement complémentaire à 15:56:05 UTC

Une nouvelle lecture de l'API fournisseur confirme **78 crédits consommés et
24 requêtes supplémentaires**, exactement les 24 tentatives du registre. Le décalage
immédiat de six crédits venait donc du délai de mise à jour observé; il est résolu.
Les 618 crédits réservés restent conservés: les 540 de différence correspondent
aux marges gTFA non remboursées dans le compteur monotone. Onze lectures d'API
administrative ont été réalisées pour l'inventaire et les rapprochements; elles
sont distinguées des 24 RPC et n'ajoutent aucun débit observé à ce rapprochement.
Prochaine priorité effective: suivre la récurrence et le stockage, puis traiter
l'arriéré dans sa part du budget global. Aucun quota supplémentaire n'est requis
pour le fonctionnement borné actuellement déployé.

## Arrêt brutal du parent — correctif complémentaire à 16:02 UTC

Un test supplémentaire sur serveur HTTP local a reproduit une admission concurrente:
le parent était tué pendant la réponse, mais l'enfant HTTP continuait et le second
worker obtenait le verrou. Le test échouait donc avant correction. Le commit
`52e8579ab69632e8828786264a38a4e4b67638bb` transmet le descripteur du verrou au
processus HTTP et lui impose aussi une alarme indépendante. Après mort du parent,
le verrou reste détenu jusqu'à la fin de l'enfant; son échéance reste effective.

Après correction: **304 tests passés, 2 ignorés**, dont **56 tests collecteur**.
Le nouveau test tue réellement le parent, constate le refus du second worker,
puis sa possibilité de reprise après extinction de l'enfant. Ruff passe.
SAR et le service ont été redéployés sur ce même commit à **16:02:34 UTC**, après
pause/drainage et constat d'absence des anciens processus/verrous. Le compteur
**139 846** et l'échéance **16:04:03 UTC** sont conservés. Le troisième déclenchement
avait eu lieu à 15:59:03 avant ce redéploiement. Le LaunchAgent accorde désormais
40 secondes à l'arrêt gracieux pour laisser finir une échéance réseau de 30 secondes.
Les résultats antérieurs ci-dessus restent attribués à leurs SHA et heures exacts;
les observations ultérieures sont consignées dans le checkpoint privé courant.
