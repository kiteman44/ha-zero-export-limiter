# Zero Export Limiter

[English](README.md) · **Français** · [Deutsch](README.de.md)

Intégration Home Assistant qui maintient l'injection réseau proche de zéro en
ajustant la **limite de puissance non persistante** d'un ou plusieurs
micro-onduleurs (Hoymiles via OpenDTU ou AhoyDTU, ou tout onduleur exposant
sa limite de puissance en watts sous forme d'entité `number`).

Elle fonctionne comme une boucle de régulation native et asynchrone, et non
comme une automatisation. Elle se configure entièrement depuis l'interface et
dispose d'un **mode observation** pour l'essayer sans risque à côté de votre
installation actuelle.

> [!WARNING]
> N'utilisez qu'une limite **non persistante**. Écrire une limite persistante
> plusieurs fois par jour use la mémoire flash de l'onduleur. L'intégration
> refuse les entités qui ressemblent à une limite persistante, mais elle ne
> peut pas tout détecter : vérifiez ce que vous sélectionnez.

## Fonctionnement

- **Un plafond commun à tous les panneaux.** Un onduleur à plusieurs entrées
  répartit sa limite à parts égales entre ses entrées MPPT. L'intégration
  calcule donc un plafond unique par panneau `c` et règle chaque onduleur à
  `entrées × c`. Aucun onduleur n'est prioritaire.
- **En cas d'injection**, elle calcule `c` exactement (« remplissage » sur tous
  les panneaux de tous les onduleurs actifs) pour ramener le réseau à la marge
  cible. Dans ce cas, une limite ne peut que baisser.
- **En cas d'achat** avec des panneaux bridés, elle attend une courte fenêtre
  de confirmation et retient le plus petit achat observé, pour ignorer les
  charges brèves. Elle ne remonte ensuite que les onduleurs qui ont des
  panneaux bridés, de `besoin / nombre de panneaux bridés` par panneau.
- **Onduleurs ignorés** : injoignables, qui ne produisent pas, ou dont la
  limite est illisible.
- **Suivi des commandes** : la dernière commande sert de limite courante
  jusqu'à ce que l'onduleur la confirme. Cela évite les doubles corrections
  quand l'entité limite est en retard. Un temps de stabilisation empêche les
  hausses fondées sur des mesures périmées.
- **Mesures fraîches** : après une commande, le calcul suivant attend (15 s au
  plus) que les onduleurs annoncent leur nouvelle puissance. Le compteur réagit
  en premier, et mélanger mesures neuves et anciennes fait trop corriger. Une
  injection au-delà du seuil d'injection immédiate n'est jamais retardée.

## Sécurité

- **Capteur réseau perdu** : s'il est indisponible ou ne remonte plus rien,
  les limites sont gelées. Après un délai réglable, une action est appliquée :
  descendre à une limite de repli (par défaut le minimum), laisser les limites
  telles quelles, ou les remettre au maximum.
- **Limitation du nombre de commandes** : au plus *N* commandes par minute et
  par onduleur (6 par défaut). Les oscillations sont détectées et signalées.
- **Bornes** : les limites min et max sont toujours respectées.
- **Action à l'arrêt** : à l'arrêt de Home Assistant, à la coupure de la
  régulation ou au passage en observation, les limites sont remises au
  maximum. Désactivable.
- **Réparations** : une alerte est créée pour une entité limite qui ressemble
  à une limite persistante, et pour un capteur réseau perdu depuis plus de
  10 minutes.

## Prérequis

- Home Assistant 2025.3 ou plus récent (2026.3 ou plus pour afficher l'icône).
- Un capteur de puissance réseau qui se met à jour souvent : idéalement toutes
  les quelques secondes ; des trous de plus d'une minute ralentissent la
  régulation.
- Pour chaque onduleur, une limite de puissance **non persistante** exposée en
  entité `number` en watts. Avec OpenDTU en MQTT, c'est en général
  `number.<onduleur>_limit_nonpersistent_absolute`. Les limites en pourcentage
  ne sont pas prises en charge.
- Conseillé : un capteur de puissance DC par entrée, pour détecter précisément
  les panneaux bridés, et des capteurs binaires *joignable* / *produit*.

## Installation

### HACS (dépôt personnalisé)

1. HACS → ⋮ → *Dépôts personnalisés* → ajouter
   `https://github.com/kiteman44/ha-zero-export-limiter`, catégorie *Intégration*.
2. Installer **Zero Export Limiter** puis redémarrer Home Assistant.

### Manuelle

Copier `custom_components/zero_export_limiter` dans le dossier
`config/custom_components` puis redémarrer Home Assistant.

## Configuration

*Paramètres → Appareils et services → Ajouter une intégration → Zero Export Limiter*

1. **Mesure du réseau.** Au choix :
   - un ou plusieurs capteurs de puissance signés (+ achat, − injection). Avec
     un capteur par phase, c'est leur somme qui est régulée ;
   - des capteurs d'achat et d'injection séparés (par exemple les valeurs de
     consommation et d'injection d'un compteur communicant).

   Une option *Inverser le signe* existe, et les kW sont convertis
   automatiquement.
2. **Réglages** : marge cible, délais, sécurité. Les valeurs par défaut
   conviennent à la plupart des installations.
3. **Ajouter un onduleur** (à répéter pour chaque onduleur) :
   - **obligatoire** : nom, entité limite non persistante (W), puissance max,
     nombre d'entrées MPPT, capteur de puissance AC ;
   - **optionnel** : limite min (3 % du max par défaut), un capteur de
     puissance DC par entrée, capteur de puissance DC totale (pour estimer le
     rendement), capteurs binaires *joignable* et *produit*, seuils.

   Sans capteurs par entrée, la puissance AC est répartie à parts égales entre
   les entrées.

L'intégration démarre en mode **observation**. Passez le sélecteur *Mode* sur
*Actif* quand ses décisions vous conviennent.

Les réglages se modifient ensuite avec *Configurer* ; chaque onduleur a son
propre menu *Reconfigurer*.

### Panneau latéral

L'intégration ajoute une page **Zero Export Limiter** dans la barre latérale
(administrateurs uniquement). Elle affiche :

- un schéma en direct des flux d'énergie entre les panneaux, les onduleurs,
  la maison et le réseau, avec la limite actuelle de chaque onduleur,
  en cinq styles à choisir juste au-dessus (le style *Maison* suit aussi le
  soleil et votre entité météo, s'il y en a une) ;
- la courbe du jour (réseau et production) et l'énergie injectée ;
- les commandes *Mode* et *Régulation* ;
- tous les réglages, classés par rôle, avec une explication en langage
  courant, l'effet d'une valeur plus haute ou plus basse et la valeur
  conseillée ;
- les réglages propres à chaque onduleur.

Les modifications sont vérifiées puis enregistrées toutes ensemble ou pas du
tout ; l'intégration se recharge et continue de réguler. Le panneau n'écrit
jamais lui-même de limite sur un onduleur. Ajouter un onduleur ou changer les
capteurs du réseau se fait toujours dans *Paramètres → Appareils et
services*. Les animations suivent la préférence système *réduire les
animations* et peuvent être activées ou coupées en bas de la page.

### Référence des réglages

| Réglage | Défaut | Rôle |
|---|---|---|
| Marge cible | 15 W | Puissance réseau visée. Positive = garder un petit achat pour ne rien injecter. |
| Seuil de variation | 20 W | Une variation du réseau au moins aussi grande déclenche un calcul. |
| Période d'évaluation | 10 s | Intervalle de la vérification périodique. |
| Écart périodique | 40 W | La vérification périodique n'agit que si le réseau est au moins à cet écart de la cible… |
| Évaluation forcée | 30 s | …ou si aucun calcul n'a eu lieu depuis cette durée. |
| Délai initial | 5 s | Attente avant d'agir, pour laisser la mesure se stabiliser. |
| Réaction immédiate (injection / achat) | 150 W / 1000 W | Au-delà, pas de délai initial. |
| Confirmation d'achat | 10 s | Un achat doit durer ce temps avant qu'une limite soit remontée (charges brèves ignorées). |
| Temps de stabilisation | 5 s | Pas de hausse sur un onduleur pendant ce temps après une commande. |
| Commandes max par minute | 6 (1–8) | Par onduleur. Protège l'onduleur et la liaison radio. |
| Capteur réseau perdu après | 180 s | Capteur muet ou indisponible pendant cette durée = perdu. |
| Si le capteur réseau est perdu | Descendre à la limite de repli | Ou *Laisser les limites telles quelles*, ou *Remettre les limites au max*. |
| Limite de repli | 0 % | Pourcentage du max, jamais sous la limite min de l'onduleur. |
| À l'arrêt de l'intégration | Remettre les limites au max | Ou *Laisser les limites telles quelles*. |
| Mode initial | observation | Mode utilisé à la création de l'intégration. |
| Rendement (avancé) | 0,95 (0,85–1,00) | Estimation du rendement AC/DC pour convertir la puissance des panneaux en AC. |
| Puissance DC minimale (avancé) | 50 W | En dessous, le rendement par défaut est utilisé. |

Par onduleur (section *Seuils*), les valeurs par défaut dépendent de la
présence de capteurs par entrée :

| Seuil | Capteurs par entrée | Puissance AC seule |
|---|---|---|
| Baisse minimale | 8 W | 10 W |
| Hausse minimale | 20 W | 10 W |
| Panneau saturé s'il est à moins de | 8 W | 15 W |
| … ou à moins de (% de sa part) | 10 % | 12 % |

## Passer d'une automatisation ou d'un script à l'intégration

1. Laissez votre automatisation actuelle en service.
2. Ajoutez l'intégration en mode **observation** avec les mêmes onduleurs.
   Elle calcule et journalise les commandes qu'elle enverrait, sans rien
   envoyer.
3. Après une journée ensoleillée avec de l'injection, comparez les deux avec
   `tools/compare_reference.py` (voir [Développement](#développement)) ou en
   regardant les capteurs *Limite calculée* à côté de vos entités limite.
4. Désactivez votre automatisation, puis passez le *Mode* sur **Actif**. Ne
   laissez jamais les deux piloter le même onduleur.
5. Pour revenir en arrière, repassez le *Mode* en *Observation* (les limites
   reviennent au max) et réactivez votre automatisation.

## Entités

| Entité | Description |
|---|---|
| Mode (select) | `observation` (calcule et journalise seulement) / `actif` |
| Régulation (switch) | Active ou coupe la régulation |
| Remettre les limites au max (bouton) | En mode actif uniquement |
| État | régulation, observation, en veille, mesure réseau indisponible, désactivée, limitée |
| Puissance réseau, Production | Puissance réseau nette utilisée pour la régulation, production AC totale |
| Bridage actif (binaire) | Une partie de la production est retenue par une limite |
| Réserve de limite | Σ (max − limite) : majorant de la puissance bridée |
| Surplus disponible (minimal) | Injection actuelle : puissance utilisable sans acheter |
| Dernière décision | Heure de la dernière commande, avec tous les détails en attributs |
| Commandes aujourd'hui, Énergie injectée aujourd'hui | Compteurs journaliers |
| Par onduleur | Limite calculée, pris en compte, limite suivie, panneaux saturés, rendement, dernière commande, commandes dernière heure, oscillation |

*Bridage actif*, *Réserve de limite* et *Surplus disponible* sont prévus pour
vos propres automatisations, par exemple augmenter pas à pas le courant de
charge d'une voiture électrique tant que la production est bridée.

## Journaux

```yaml
logger:
  logs:
    custom_components.zero_export_limiter: debug
```

Au niveau `info`, chaque décision qui envoie une commande (ou l'enverrait, en
mode observation) est journalisée sur une ligne.

## FAQ

**Pourquoi une intégration plutôt qu'une automatisation ?**
La logique de régulation est la même, mais l'intégration garde son état en
mémoire (dernière commande, acquittement, stabilisation, fenêtre de
confirmation, limitation du nombre de commandes), gère explicitement la perte
de capteurs et les redémarrages, se configure depuis l'interface et est
couverte par des tests automatiques. Une automatisation se modifie plus
facilement à chaud, mais elle est plus difficile à lire, à tester et à
partager.

**Est-ce plus rapide qu'une automatisation ?**
Pas avec les réglages par défaut, qui reproduisent une automatisation
éprouvée. Le temps de réaction est limité par le matériel : la fréquence du
compteur et l'onduleur, qui met quelques secondes à recevoir, appliquer et
confirmer une nouvelle limite. Vous pouvez raccourcir le délai initial et la
confirmation d'achat, mais aller plus vite que la réponse de l'onduleur fait
osciller la limite. Utilisez le mode observation et les capteurs *Dernière
commande* / *Limite suivie* pour voir à quelle vitesse vos onduleurs
réagissent.

**Est-ce que ça écrit dans la mémoire flash de l'onduleur ?**
Seulement si vous choisissez une entité limite persistante, ce que la
configuration essaie de refuser. Utilisez la limite non persistante.

**Que se passe-t-il quand Home Assistant redémarre ?**
À l'arrêt, les limites sont remises au maximum (sauf si *À l'arrêt de
l'intégration* vaut *Laisser les limites telles quelles*). Au démarrage, le mode et l'interrupteur de
régulation sont restaurés, et la régulation reprend à la première mesure
réseau.

**Puis-je utiliser le surplus pour une voiture électrique, un chauffe-eau ou
une batterie ?**
L'intégration ne fait que limiter la production. Utilisez les entités *Bridage
actif*, *Réserve de limite* et *Surplus disponible* dans vos automatisations
pour démarrer ou augmenter une charge ; l'intégration remonte ensuite d'elle-même
les limites à mesure que la consommation augmente.

**Est-ce compatible avec une batterie ou un onduleur hybride ?**
Elle ne pilote que des onduleurs qui exposent une limite de puissance. Une
batterie qui se charge sur l'injection ou se décharge pour couvrir l'achat
agit aussi sur la puissance réseau : les deux régulations peuvent se
contrarier. Cette configuration n'est pas testée.

**Monophasé ou triphasé ?**
Les deux. Avec un capteur par phase, c'est la **somme** qui est régulée. Si
votre compteur ou votre contrat compte l'injection phase par phase sans
compensation, une phase peut encore injecter pendant qu'une autre achète.

**Plusieurs onduleurs de tailles différentes ?**
Oui. Ils sont gérés ensemble via le plafond commun par panneau : les panneaux
sont bridés de façon égale, quel que soit l'onduleur auquel ils sont
raccordés.

## Dépannage

| Symptôme | À vérifier |
|---|---|
| État « En veille » | Aucun onduleur actif : injoignable, ne produit pas, ou limite illisible. Normal la nuit. |
| État « Mesure réseau indisponible » | Le capteur réseau est indisponible ou muet depuis le délai configuré. |
| État « Limitée (anti-emballement) » | Le nombre max de commandes par minute est atteint. Souvent signe d'oscillation. |
| *Oscillation* activé | La limite monte et descend sans arrêt : augmentez les seuils ou la marge, ou vérifiez la fréquence du compteur. |
| *Limite calculée* reste vide | Aucune commande n'a encore été nécessaire, ou l'onduleur n'est pas actif. |
| Onduleur refusé à la configuration | L'entité limite ressemble à une limite persistante, est en %, ou est déjà utilisée par un autre onduleur. |

Pour signaler un problème, joignez les **diagnostics** (page de l'intégration
→ ⋮) : les identifiants d'entités y sont masqués.

## Limitations

- Les limites en pourcentage et les limites persistantes ne sont pas prises en
  charge.
- Un seul régulateur par instance Home Assistant.
- La régulation a besoin d'un capteur réseau assez rapide ; avec une mise à
  jour par minute ou moins, l'injection est corrigée en retard.
- L'injection par phase (sans compensation) n'est pas régulée phase par phase.

## Désinstallation

Supprimez l'intégration dans *Paramètres → Appareils et services*. Avec
l'action à l'arrêt par défaut, les limites reviennent au maximum. Retirez-la
ensuite de HACS (ou supprimez `custom_components/zero_export_limiter`) puis
redémarrez Home Assistant.

## Développement

Voir la section *Development* du [README anglais](README.md#development) :
logique pure dans `algorithm.py`, rejeu de journées réelles anonymisées,
outils d'export d'historique, de comparaison et de génération des traductions
et de l'icône.

## Licence

MIT
