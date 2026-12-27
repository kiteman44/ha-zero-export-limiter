# Zero Export Limiter — Cahier des charges (v0.1, brouillon à valider)

Intégration custom Home Assistant, domaine **`zero_export_limiter`**, distribuée via HACS.
But : piloter la **limite de puissance non persistante** d'un ou plusieurs micro-onduleurs pour viser une injection nulle (autoconsommation), sans priorité entre onduleurs, avec un **plafond commun par panneau**.

Ce document est générique : il ne contient aucune donnée propre à une installation. Les valeurs par défaut reproduisent une automatisation de référence (« v13 ») éprouvée sur 3 onduleurs Hoymiles HMS.

---

## 1. Périmètre

**Dans le périmètre**
- 1 à n onduleurs ajoutés, modifiés ou retirés depuis l'interface (config subentries).
- Toute entité `number` qui fixe une limite **en watts, non persistante** : OpenDTU, AhoyDTU, etc. Aucune dépendance à OpenDTU.
- Tout compteur réseau : monophasé ou triphasé, Shelly, Linky (TIC), compteur Modbus, etc.
- Mode **observation** (calcule et journalise sans rien envoyer) et mode **actif**.
- Capteurs exposés pour des automatisations externes (recharge VE, etc.).

**Hors périmètre (v1)**
- La coordination avec la recharge d'un véhicule ou d'une batterie, que l'utilisateur gère par ses propres automatisations.
- Les entités de limite en pourcentage (prévu pour une version ultérieure, avec conversion).
- Les priorités entre onduleurs.
- **Toute écriture de limite persistante** (interdit, voir §6).

Version minimale de Home Assistant : **2025.3** (subentries). Elle sera ajustée si une API plus récente est nécessaire.

---

## 2. Configuration

### 2.1 Entrée principale (« site ») : réglages globaux

Configurée à l'installation et modifiable par le flux d'options.

| Réglage | Défaut | Plage | Rôle |
|---|---|---|---|
| **Mesure réseau** | — | voir 2.1.1 | Puissance nette au point de raccordement |
| Marge cible | 15 W | 0–200 | Achat visé en régime établi (`réseau = marge`) |
| Seuil de saut (événement capteur) | 20 W | 1–500 | Une variation inférieure ne déclenche pas d'évaluation |
| Période d'évaluation | 10 s | 2–60 | Évaluation périodique |
| Écart périodique | 40 W | 0–500 | L'évaluation périodique n'agit que si \|réseau − marge\| ≥ cet écart… |
| Évaluation forcée | 30 s | 10–300 | …ou si ce délai est écoulé depuis la dernière évaluation |
| Délai initial | 5 s | 0–30 | Attente avant d'agir (lisse les mesures) |
| Réaction immédiate si injection > | 150 W | 0–5000 | Pas de délai initial |
| Réaction immédiate si achat > | 1000 W | 0–10000 | Pas de délai initial |
| Confirmation d'achat | 10 s | 0–30 | Avant une hausse, on retient le plus petit achat de la fenêtre |
| Commandes max par minute et par onduleur | **6** | 1–**8** | Anti-emballement |
| Capteur réseau considéré perdu après | 180 s | 30–1800 | Sans nouvelle valeur ni relecture (`last_reported`). 180 s et non 60 s : un compteur peut rester plus d'une minute sans publier (73 s observées sur l'installation pilote) |
| Action si capteur réseau indisponible ou figé | Limite de repli | Geler / Remettre au max / Limite de repli | Appliquée **après** le délai ci-dessus. Pendant ce délai, les limites sont gelées |
| Limite de repli | 0 % (donc la limite min de chaque onduleur) | 0–100 % du max | Utilisée si l'action choisie est « Limite de repli ». La valeur est toujours bornée au min de l'onduleur |
| Action à l'arrêt de l'intégration | Remettre au max | Laisser / Remettre au max | Arrêt, désactivation, mise à jour ou passage en observation |
| Rendement par défaut | 0,95 | 0,5–1 | Si DC trop faible ou capteur DC absent |
| Bornes du rendement estimé | 0,85–1,00 | | Le rapport AC/DC est borné dans cette plage |
| DC minimal pour estimer le rendement | 50 W | | |
| Mode au démarrage | Observation | Observation / Actif | Mode à la première installation |

Les réglages avancés (rendement, évaluation forcée…) sont regroupés dans une section repliée.

#### 2.1.1 Mesure réseau (générique)

Deux façons de la décrire, au choix dans le flux :

1. **Un ou plusieurs capteurs nets signés, additionnés** : positif = achat, négatif = injection. Un seul capteur (Shelly EM, Shelly Pro 3EM « total »…) ou un par phase en triphasé.
2. **Capteurs achat et injection séparés**, tous deux positifs : net = Σ achat − Σ injection. C'est le cas du Linky en mode TIC standard, par exemple.

Options communes :
- **Inverser le signe**, pour les compteurs qui comptent l'injection en positif.
- Conversion automatique **kW → W** d'après `unit_of_measurement`.
- Validation : `device_class: power` et unité W ou kW, sinon un avertissement s'affiche.

En triphasé, c'est la **somme des phases** qui est régulée : on suppose un compteur à bilan, comme en France. La régulation phase par phase n'est pas prévue en v1.

### 2.2 Onduleurs (subentries « onduleur »)

| Réglage | Obligatoire | Défaut | Remarque |
|---|---|---|---|
| Nom | oui | | |
| Entité limite (`number`, W, **non persistante**) | oui | | Contrôles au §6.1 |
| Puissance max (W) | oui | | **Saisie**, pas lue depuis l'entité, dont le `max` peut dépasser la puissance réelle |
| Limite min (W) | oui | 3 % du max | |
| Nombre d'entrées MPPT | oui | 1 | 1 à 6 |
| Capteur puissance AC | oui | | |
| Capteurs puissance par entrée (DC) | non | | S'ils sont fournis, il en faut exactement autant que d'entrées |
| Capteur puissance DC totale | non | | Sert à estimer le rendement |
| Binary_sensor « joignable » | non | | S'il est absent, on se fie à la disponibilité de l'entité limite |
| Binary_sensor « produit » | non | | S'il est absent : produit si AC > 5 W |
| Seuil d'envoi en baisse | non | 8 W (mode panneaux) / 10 W (mode AC) | |
| Seuil d'envoi en hausse | non | 20 W (mode panneaux) / 10 W (mode AC) | |
| Saturation : marge absolue / relative | non | 8 W / 10 % (mode panneaux) ; 15 W / 12 % (mode AC) | |

**Deux modes de mesure par onduleur**, choisis automatiquement :
- **Mode panneaux** : des capteurs par entrée sont fournis. Chaque entrée est un panneau, ramené en AC par le rendement estimé.
- **Mode AC** : aucun capteur par entrée. La puissance AC est répartie en **N panneaux virtuels égaux** (N = nombre d'entrées). Avec 1 entrée, c'est exactement le traitement du 500 dans la v13. Avec plusieurs entrées, le modèle est approché, car on suppose les panneaux identiques.

---

## 3. Algorithme

Fidèle à la v13. Les différences sont signalées par **[Amélioration]** et justifiées au §4.

### 3.1 Déclenchement
- **Sur événement** : nouvelle valeur réseau dont l'écart à la précédente est ≥ seuil de saut.
- **Périodique** : toutes les *période* secondes, si \|réseau − marge\| ≥ écart périodique, **ou** si la dernière évaluation date de plus que le délai d'évaluation forcée.
- Une seule évaluation à la fois. **[Amélioration]** Un déclenchement qui arrive pendant une évaluation n'est pas perdu : il relance une évaluation à la fin de la courante, avec des valeurs fraîches. La v13 abandonne en silence ce qui dépasse 2 en file.

### 3.2 Préconditions
- Mesure réseau valide (numérique, non figée). Sinon, voir §5.
- Au moins un onduleur **actif** : joignable, produisant, avec une limite lisible. Les onduleurs inactifs sont ignorés : ni calculés, ni commandés.

### 3.3 Délai initial
Attente du délai initial (5 s), **sauf** si injection > 150 W ou achat > 1000 W. La mesure réseau est ensuite **relue**.

### 3.4 Grandeurs par onduleur actif *i*
- `L_i` = **limite courante**. **[Amélioration]** C'est la dernière limite commandée tant que l'onduleur ne l'a pas confirmée, sinon la valeur de l'entité (§3.7).
- `η_i` = AC/DC borné à [0,85 ; 1] si DC > 50 W, sinon 0,95.
- Panneaux : en mode panneaux, `p_ij = P_DC,ij × η_i` pour j = 1..N_i ; en mode AC, `p_i1 = P_AC,i` (N_i = 1).
- Plafond par panneau : `cap_i = L_i / N_i`.
- Panneau saturé : `p_ij ≥ cap_i − max(s_abs, s_rel × cap_i)`. `n_sat,i` = nombre de panneaux saturés.

### 3.5 Branche injection (réseau < 0)
1. On rassemble tous les panneaux `p` des onduleurs actifs, triés par ordre croissant (s_1 ≤ … ≤ s_n).
2. Objectif : `T = Σp + réseau − marge`, la production totale visée.
3. **Remplissage de niveau** : on cherche `c` tel que `Σ min(p_k, c) = T`. On parcourt k = 1..n avec `c = (T − Σ_{m<k} s_m) / (n − k + 1)`, et on s'arrête au premier `c ≤ s_k`. Si aucun ne convient, `c = s_n`.
4. Pour chaque onduleur actif : `L'_i = clamp(N_i × c, min_i, max_i)`, puis `L'_i = min(L'_i, L_i)`. **Une limite ne peut que baisser.**
5. Envoi si `L_i − L'_i ≥ seuil baisse_i`, valeur arrondie au watt.

### 3.6 Branche achat (réseau − marge > 0 et au moins un panneau saturé)
1. Confirmation : on attend le délai de confirmation, puis `besoin = min(réseau_t0, réseau_t0+5s) − marge`. Si `besoin ≤ 0`, on ne fait rien (charge brève). **[Amélioration]** Cette attente n'est pas bloquante. Les saturations sont celles mesurées à t0, comme dans la v13.
2. `n_sat = Σ n_sat,i` et `Δc = besoin / n_sat`.
3. Pour chaque onduleur qui a au moins un panneau saturé : `L'_i = clamp(L_i + N_i × Δc, min_i, max_i)`.
4. Envoi si `L'_i − L_i ≥ seuil hausse_i`.
5. Les onduleurs sans panneau saturé ne bougent pas.

### 3.7 Suivi des commandes **[Amélioration]**
Pour chaque onduleur, l'intégration retient : la dernière valeur commandée, l'heure de l'envoi et l'état (*en attente* / *confirmée*).
- **Confirmée** quand l'entité limite affiche la valeur commandée (± 1 W). Si rien n'est confirmé au bout de 15 s, on reprend la valeur de l'entité et on journalise un avertissement.
- **Changement extérieur** : si l'entité prend une valeur qui n'a pas été commandée (redémarrage matinal sur la limite persistante, autre automatisation, réglage manuel), elle devient la nouvelle limite courante, sans réaction brutale.
- **Temps de stabilisation** (défaut 5 s, réglage avancé) : après une commande, aucune **hausse** n'est envoyée au même onduleur avant que ses mesures aient pu suivre. Les baisses restent permises immédiatement, pour limiter l'injection.

### 3.8 Matin, soir, nuit
- **Matin** : l'onduleur redevient joignable et produisant, souvent avec sa limite persistante (souvent son max). Il est repris tel quel (§3.7), puis la régulation fait baisser la limite si on injecte.
- **Soir / nuit** : l'onduleur n'est pas producteur, donc il est ignoré et ne reçoit aucune commande.

---

## 4. Justification des améliorations

| Amélioration | Problème dans la v13 | Effet attendu |
|---|---|---|
| Boucle asynchrone et relance sans perte (3.1) | `queued, max 2` peut abandonner des déclenchements ; les délais bloquent | Aucun événement perdu, réaction au moins aussi rapide |
| Limite courante = dernière commande (3.4, 3.7) | La limite relue peut être en retard sur la commande, d'où un risque de double correction | Moins de commandes inutiles et d'à-coups |
| Prise en compte des changements extérieurs (3.7) | Implicite seulement | Reprise propre le matin, cohabitation avec un réglage manuel |
| Stabilisation après commande (3.7) | Implicite via le délai de 5 s | Hausses fondées sur des mesures à jour |
| Détection du capteur figé (§5) | Seul « indisponible » est détecté | Pas de régulation sur une valeur gelée |
| Anti-emballement, bornes, refus des limites persistantes (§6) | Absents | Sécurité et protection de la flash |
| Seuils réglables, modes panneaux/AC | Codés en dur par onduleur | Généricité ; les défauts reproduisent la v13 |

Ces améliorations seront **vérifiées en mode observation** contre la v13 avant la bascule. Celles qui dégradent les performances seront désactivables.

**Performances cibles** (référence : journée ensoleillée de l'installation pilote) : injection ≤ 2 % de la production, réaction médiane ≤ 4 s, ≤ 22 changements de limite par heure et par onduleur, remontée ≤ 9 s après le redémarrage d'une grosse charge.

---

## 5. Capteur réseau indisponible ou figé

1. Si la valeur réseau est non numérique (`unavailable`, `unknown`) : **aucune commande**, limites gelées, état `grid_unavailable`.
2. Si aucune valeur valide n'est arrivée depuis le délai configuré (180 s par défaut, calculé sur `last_reported`), l'action configurée s'applique **une fois par onduleur**, y compris pour ceux qui se mettent à produire pendant la panne :
   - **Geler** : on laisse les limites telles quelles. On injecte si la consommation baisse ;
   - **Remettre au max** : toutes les limites au max, ce qui privilégie la production au risque d'injecter ;
   - **Limite de repli** (défaut) : toutes les limites à X % du max, bornées au min. Une limite déjà plus basse n'est pas remontée. C'est le choix sûr d'un « zéro injection » : on perd un peu de production pendant la panne, mais on n'injecte quasiment pas.
3. Retour du capteur : la régulation reprend normalement.
4. Un problème est signalé dans **Paramètres → Réparations** si la panne dure plus de 10 min.

---

## 6. Protections

### 6.1 Limite persistante interdite
- À la configuration, l'entité est **refusée** si son `entity_id` ou son nom contient `persistent` sans `nonpersistent` / `non_persistent` / `non persistent`. Elle est aussi refusée si elle est exprimée en `%`, car le pourcentage n'est pas pris en charge en v1.
- Si l'entité choisie ne mentionne rien, la configuration est acceptée avec un **avertissement** explicite dans le formulaire : « assurez-vous qu'il s'agit d'une limite non persistante ».
- Le contrôle est refait à chaque démarrage. En cas de doute, une Réparation est créée.

### 6.2 Bornes
Toute valeur envoyée est bornée à [min_i ; max_i], arrondie au watt, et jamais en dessous de 0.

### 6.3 Anti-emballement
- Au maximum *N* commandes par minute et par onduleur (défaut 6, max 8) sur une fenêtre glissante. Au-delà, la commande est différée et un compteur de diagnostic augmente.
- Détection d'oscillation : plus de 6 inversions hausse/baisse en 2 min sur un onduleur. L'événement est journalisé et signalé par un capteur de diagnostic, sans arrêt automatique en v1.

### 6.4 Arrêt et redémarrage
- À l'arrêt de l'intégration (déchargement, désactivation, arrêt de HA, passage en observation), l'action configurée s'applique : **remettre au max** (défaut) ou laisser.
- Au démarrage, aucune commande n'est envoyée avant que les capteurs aient une valeur valide.

### 6.5 Onduleur injoignable
Il est ignoré, aucune commande ne lui est envoyée. Il sort aussi du calcul du plafond `c`.

---

## 7. Modes et commandes

| Entité | Type | Rôle |
|---|---|---|
| Mode | `select` : observation / actif | En observation, tout est calculé et journalisé, rien n'est envoyé |
| Régulation | `switch` | Arrêt complet de la régulation (plus aucun calcul ni commande) |
| Remettre les limites au max | `button` | Action manuelle (refusée en mode observation) |

---

## 8. Capteurs exposés

### 8.1 Appareil « Zero Export Limiter » (global)

| Entité | Unité | Description |
|---|---|---|
| État | enum | `regulating`, `observing`, `idle` (aucun onduleur actif), `grid_unavailable`, `disabled`, `rate_limited` |
| Puissance réseau (nette) | W | Mesure agrégée, utile pour le triphasé et les capteurs séparés |
| Production totale | W | Σ AC des onduleurs actifs |
| Bridage actif | binary | Au moins un onduleur actif est sous son max avec un panneau saturé |
| Réserve de limite | W | Σ (max − limite) des onduleurs actifs : **majorant** de la production bridée |
| Surplus disponible (minimal) | W | max(0, −réseau) : ce qu'on peut consommer en plus **sans acheter et sans compter sur le débridage** |
| Plafond par panneau `c` | W | Dernière valeur calculée |
| Dernière décision | horodatage | Heure de la dernière décision qui a envoyé (ou aurait envoyé) une commande. Attributs : branche, réseau, `c`, besoin, et pour chaque onduleur ancienne et nouvelle limite, panneaux saturés, envoi, raison |
| Commandes envoyées (aujourd'hui) | — | Compteur remis à zéro à minuit |
| Énergie injectée | Wh | Intégrale de la partie négative du réseau, pour suivre la performance |

Note sur le **surplus** : quand les panneaux sont bridés, la puissance « cachée » n'est pas mesurable. L'intégration fournit donc un **minorant** (surplus disponible minimal) et un **majorant** (réserve de limite), plus l'indicateur de bridage. Une automatisation de recharge peut augmenter son courant pas à pas tant que le bridage est actif. L'« injection évitée » n'est pas mesurable directement et n'est donc pas exposée en v1.

### 8.2 Par onduleur (un appareil par subentry)

| Entité | Unité | Description |
|---|---|---|
| Limite calculée | W | Ce que l'intégration a envoyé, ou enverrait en observation |
| Limite courante suivie | W | Valeur retenue (§3.7) |
| Panneaux saturés | — | n_sat,i |
| Rendement estimé | % | η_i |
| Pris en compte | binary | Actif dans le dernier calcul |
| Dernière commande | horodatage | |
| Commandes (dernière heure) | — | |

Les capteurs de diagnostic sont classés en `entity_category: diagnostic`.

---

## 9. Journalisation, observation et diagnostics

- **Journal HA** (`custom_components.zero_export_limiter`) : une ligne par décision, au niveau INFO quand une commande est envoyée (ou le serait, en observation) et DEBUG sinon. Elle contient l'horodatage, la branche, le réseau, `c`, et pour chaque onduleur L, L', le seuil, la décision et la raison.
- **Mode observation** : même calcul qu'en actif, à partir des **limites réelles** (posées par l'ancienne automatisation). Cela permet la comparaison directe. Aucun fichier n'est écrit dans `/config`.
- **Script de comparaison** (hors intégration, dans `tools/`) : il lit l'historique par l'API REST en lecture seule, puis compare les décisions de l'intégration (attributs de « Dernière décision ») aux limites réellement envoyées par l'automatisation. Il en tire les écarts, les délais et le nombre de commandes.
- **Diagnostics** : un téléchargement depuis la page de l'intégration fournit la configuration et l'état interne, les identifiants d'entités étant **masqués**.

---

## 10. Traductions

`en` (référence), `fr` et `de` (communauté OpenDTU / AhoyDTU très germanophone) pour le flux de configuration, les options, les subentries, les entités, les erreurs et les réparations. Le README est en anglais.

---

## 11. Structure du dépôt

```
custom_components/zero_export_limiter/
  __init__.py          setup / unload, création du contrôleur
  manifest.json        domain, version, codeowners @kiteman44, iot_class: calculated, config_flow: true
  config_flow.py       flux principal + options + subentries « onduleur »
  const.py
  coordinator.py       boucle asynchrone, écoute des états, envoi number.set_value, rate limit
  algorithm.py         **logique pure, sans import HA** : water-filling, saturation, décisions
  models.py            dataclasses (InverterConfig, Snapshot, Decision…)
  sensor.py, binary_sensor.py, select.py, switch.py, button.py
  diagnostics.py
  repairs.py
  strings.json, translations/en.json, translations/fr.json, translations/de.json
  icons.json
tests/
  test_algorithm.py    tests unitaires (cas limites, équivalence v13)
  test_replay.py       scénarios rejoués depuis un historique réel anonymisé
  fixtures/            CSV anonymisés (inv_a, inv_b, inv_c, grid)
  test_config_flow.py  (pytest-homeassistant-custom-component)
tools/
  compare_v13.py       comparaison observation ↔ automatisation existante
  export_history.py    extraction et anonymisation d'un historique
.github/workflows/     hassfest, HACS validation, pytest
hacs.json, README.md, LICENSE (MIT), CHANGELOG.md
docs/                  ce cahier des charges
```

**Tests clés** :
- le water-filling est exact, y compris aux cas limites (0 panneau, T ≤ 0, T ≥ Σp) ;
- les sorties de `algorithm.py` sont **identiques à celles de la v13** sur des instantanés tirés de l'historique ;
- la limite ne fait que baisser dans la branche injection ;
- les bornes sont respectées ;
- le rate limit fonctionne ;
- un capteur figé est détecté ;
- une limite persistante est refusée ;
- le mode AC est correct pour un onduleur à 1 entrée.

---

## 12. Étapes

1. Validation de ce cahier des charges.
2. Développement et tests, en local uniquement.
3. Observation quelques jours à côté de l'automatisation existante. Copie dans `/config/custom_components` **avec accord**.
4. Bascule : désactivation de l'automatisation existante **avec accord**, passage en mode actif, suivi.
5. Publication : dépôt créé par l'utilisateur, push et release **avec accord**, dépôt personnalisé HACS, puis demande d'ajout à la liste par défaut (brands, etc.).

## 13. Points ouverts

- ~~Injection rémunérée ou pénalisée ?~~ Réponse : non rémunérée et potentiellement pénalisée. Le défaut du §5 est donc la limite de repli au min.
- ~~Capteurs de surplus suffisants ?~~ Réponse : a priori oui.
- La valeur par défaut du temps de stabilisation (5 s) sera à confirmer en observation.
