# Protocole de comparaison (phase 5), version du papier court

Statut : **brouillon à figer** par le tag Git `protocol-v1` avant tout calcul du benchmark.
Aucune expérience ne commence avant ce gel. Toute modification après le gel passe par une
version `protocol-v1.1` datée et justifiée dans `docs/decisions/`.

Ce protocole couvre le papier court (7 pages au plus). Les sujets reportés au papier complet
sont listés en section 11.

## 1. Thèse et périmètre

Thèse : le protocole d'évaluation change les conclusions en photogranulométrie, et la limite
du jeu est le nombre d'échantillons, pas le nombre d'images.

- **E1 (fuite)** : même modèle, découpage par image (A) contre par échantillon (B).
- **E2 (courbe d'apprentissage)** : erreur en fonction du nombre d'échantillons $n$ et du
  nombre de photos par échantillon $k$.
- Discussion (sans expérience dédiée) : plancher d'erreur dû à la variabilité entre photos
  d'un même échantillon, et plafond dû à la forme Weibull (section 9).

Positionnement (GRAI3, Soranzo, *Computers and Geotechnics* 199, 2026) : l'auteur reconnaît
une fuite dans GRAI1 et GRAI2 (répliques d'un même sol dans le test, augmentation avant le
découpage de validation) et la corrige par une validation croisée par groupes, mais ne chiffre
pas l'écart. Son jeu compte 58 sols et 321 photos ; son test, 10 sols et 69 photos. E1 ne
« découvre » donc pas la fuite : elle la **quantifie**, sur 321 sols et un test de 48 sols.

## 2. Données et unité d'analyse

Chiffres vérifiés sur `data_manifests/manifest.csv` :

- 321 échantillons physiques, 12 714 photos (`images_soil/`), plus 321 images de calibration.
- L'échantillon est identifié par le préfixe à 4 chiffres du nom de fichier
  (`0321_ballast_dry_tray095_01.jpg` → `0321`).
- Photos par échantillon $k_i$ : minimum 5, médiane 24, moyenne 39,6, maximum 84.
  316 échantillons ont $k_i\ge 8$, 294 ont $k_i\ge 12$.
- Matériaux : 152 `splitspoon`, 144 `bulk`, 20 `artificial`, 5 `ballast`.
  États : 6 262 photos `dry`, 6 452 `moist`.
- **Unité d'analyse : l'échantillon.** Toutes les erreurs sont agrégées par échantillon avant
  toute moyenne ou intervalle de confiance. Les photos dry et moist d'un même échantillon
  restent dans la même partition.

## 3. Découpages

**Une seule partition** 70 / 15 / 15 en **échantillons** : 225 / 48 / 48 (graine 0). Elle est
enregistrée avec `save_splits` (empreinte SHA-256) ; le test est figé et chaque accès est
journalisé (`splits/guard.py`). Aucun autre découpage, aucune répétition.

- **Protocole B (par échantillon)** : `make_splits` sur les 321 identifiants.
- **Protocole A (par image)** : même graine et mêmes fractions, mais sur les 12 714 photos.
  Ce protocole n'est utilisé que dans E1, jamais pour un résultat « propre ».

Vérification faite avec le garde-fou existant : `assert_no_leakage` passe pour la graine 0.
Les groupes contiennent 8 746 / 2 054 / 1 914 photos (`train` / `val` / `test`), d'où
l'agrégation par échantillon. Le test contient 21 `bulk`, 25 `splitspoon`, 2 `artificial` et
aucun `ballast` ; `make_splits` ne stratifie pas, et les 5 `ballast` ne permettent de toute
façon aucune conclusion séparée.

## 4. Cible et métriques

Pour les ouvertures de tamis $d_1<\dots<d_N$ (à lire dans le fichier Excel des courbes, voir
section 12), la cible est le vecteur de pourcentages passants $P=(P_1,\dots,P_N)$.
La prédiction brute est rendue monotone et bornée dans $[0,100]$ par régression isotone puis
écrêtage, de sorte que `check_psd_curve` ne signale aucun problème.

Pour un échantillon $i$, avec $\hat P$ la prédiction moyenne de ses photos de test :

$$\mathrm{MAE}_i=\frac1N\sum_{j=1}^{N}\left|P_{ij}-\hat P_{ij}\right|,\qquad
W_{1,i}=\int_{\ln d_1}^{\ln d_N}\left|F_i(d)-\hat F_i(d)\right|\,d(\ln d),$$

avec $F=P/100$ interpolée linéairement en $\ln d$ (sans extrapolation hors $[d_1,d_N]$),
et

$$\Delta_{50,i}=\left|\log_{10}\hat D_{50,i}-\log_{10}D_{50,i}\right|.$$

- **Métrique principale : $\mathrm{MAE}$** (points de pourcentage). $W_1$ et $\Delta_{50}$ sont
  secondaires ; si le classement des modèles diffère selon la métrique, on le rapporte.
- $\Delta_{50}$ n'existe que si la courbe franchit 50 % dans $[d_1,d_N]$ ; on rapporte la
  fraction d'échantillons concernés.
- Score : moyenne des métriques sur les 48 échantillons de test.

**Métriques secondaires de comparabilité (espace des paramètres).** Chaque courbe vraie est
ajustée par la loi de Weibull à deux paramètres de GRAI3,

$$F(d)=1-\exp\!\left[-(d/b)^{c}\right],$$

par moindres carrés non linéaires sur les $N$ points (d en mm). On rapporte $R^2$ et MAPE
sur $\ln b$ et sur $c$, comme dans GRAI3. Réserve : $\ln b$ prend des valeurs de signes
opposés, donc le MAPE sur $\ln b$ est instable près de zéro ; ces chiffres ne servent qu'à la
comparaison, jamais au classement des modèles.

**Ventilation.** Toutes les métriques sont aussi rapportées par état (`dry` / `moist`) et par
matériau, à titre descriptif, sans test d'hypothèse. Les 5 `ballast` sont regroupés ou omis.

## 5. Modèles et budget de réglage

Extraction de caractéristiques : DINOv2 figé, une seule passe sur les photos, mise en cache
des vecteurs (pas des images, pour la contrainte de stockage). Les photos sont lues en
flux et traitées en tuiles ; la taille et le nombre de tuiles sont fixés au pilote
(section 10) puis gelés.

| Id | Modèle | Réglage sur val |
|---|---|---|
| M0 | courbe moyenne d'entraînement (plancher trivial) | aucun |
| M1 | caractéristiques DINOv2 → régression ridge | 20 valeurs de $\lambda$ |
| M2 | caractéristiques DINOv2 → MLP à une couche cachée | 8 configurations aléatoires |
| M3a | Soranzo adapté : EfficientNetV2-S ImageNet **gelé** (1280 caractéristiques) → tête 2048-512-256-128-2, cible $(\ln b,\,c)$ | 8 configurations |
| M3b | mêmes tête et cible que M3a, caractéristiques DINOv2 | 8 configurations |

Budget des réseaux (M2, M3a, M3b) : 8 configurations, une seule graine d'initialisation
fixée, sélection sur la partition `val` uniquement. Le ridge se résout par formule fermée :
ses 20 valeurs de $\lambda$ coûtent quelques secondes.

**M3a / M3b.** Le papier GRAI3 annonce 3 837 058 paramètres entraînables sur 24 168 418 ; ce
nombre est exactement celui de la tête $1280\to2048\to512\to256\to128\to2$ (recalcul fait),
donc le backbone est gelé et M3a ne demande aucun fine-tuning. Perte MSE, Adam, lot de 32,
arrêt précoce sur `val`, comme dans le papier ; les 8 essais portent sur le taux
d'apprentissage, le dropout et la décroissance des poids. Courbe prédite :
$\hat P_j=100\left[1-\exp\!\left(-(d_j/e^{\widehat{\ln b}})^{\hat c}\right)\right]$.
La comparaison M3a contre M3b isole l'extracteur (ImageNet contre DINOv2). Comparer M3b à M2
mélange la cible (paramètres Weibull contre points de la courbe) et la tête : on le dit.
M3a est une adaptation et non une reproduction (prise de vue, jeu et échelle diffèrent).

**Échelle.** GRAI3 ramène les photos à 4,6 px/mm puis recadre en 400 × 400 px (environ
87 mm). On applique la même normalisation à M3a et M3b seulement si l'échelle de FRDR est
récupérable depuis les images de calibration ; sinon, recadrage fixe en pixels, signalé comme
écart au protocole d'origine.


## 6. E1 : fuite

Pour chaque modèle M1, M2, M3a et M3b : entraîner et évaluer sous A puis sous B, avec tous
les échantillons et toutes les photos disponibles.

Sorties : erreur sous A, erreur sous B, écart relatif

$$\rho=\frac{\mathrm{err}_B-\mathrm{err}_A}{\mathrm{err}_B},$$

et le classement des modèles sous chaque protocole. Sous A, les échantillons de test ne sont
pas les mêmes que sous B : la comparaison est non appariée.

## 7. E2 : courbe d'apprentissage

Protocole B uniquement, modèles M1 et M2 (M3a et M3b exclus de E2).

- $n\in\{20,40,80,160,225\}$ échantillons d'entraînement, sous-ensembles **emboîtés**
  (le plus petit est inclus dans le suivant).
- $k\in\{1,2,4,8,16\}$ photos par échantillon, tirées au hasard avec une graine fixée, avec
  $k_{\mathrm{eff}}=\min(k,k_i)$ ; on rapporte la part d'échantillons plafonnés.
- Validation et test inchangés : 48 et 48 échantillons.
- **Grille allégée, 12 cellules $(n,k)$** au lieu de 25 : série en $n$ à $k=8$ (20, 40, 80, 160,
  225) ; série en $k$ à $n=225$ ($k=1,2,4,16$ en plus) ; contrastes à budget égal
  $(160,2)$, $(80,2)$ et $(160,4)$.

**Contrastes à budget d'images égal** $B=n\cdot k$ : par exemple $(n,k)=(40,8)$ contre
$(160,2)$ pour $B=320$, et de même pour $B=160$ et $B=640$. C'est la réponse directe à
« plus d'échantillons ou plus de photos ? ».

Ajustement : $\mathrm{err}(n)=a\,n^{-\alpha}+b$ avec $b\ge 0$, moindres carrés non
linéaires sur les cellules de la série en $n$, intervalle par bootstrap sur les 48
échantillons de test.
Avec seulement 5 valeurs de $n$, si l'intervalle de $\alpha$ est trop large pour conclure,
on rapporte à la place les pentes empiriques entre points consécutifs en échelle log-log.

## 8. Statistiques

- Intervalles : bootstrap par grappes, en rééchantillonnant les 48 échantillons de test
  (10 000 tirages).
- Comparaison de deux modèles sur le même test : différence appariée par échantillon,
  même bootstrap.
- Une seule partition : la variabilité due au découpage n'est pas mesurée. À écrire comme
  limite dans le papier ; les intervalles ci-dessus ne couvrent que le choix des échantillons
  de test.
- Aucune p-valeur ne sert de critère unique ; on donne les estimations et leurs intervalles.

## 9. Plancher d'erreur et plafond Weibull (discussion)

**Plafond Weibull.** GRAI3 reconnaît qu'une loi à deux paramètres est unimodale et lisse et
ne peut pas représenter les distributions discontinues. Pour chaque échantillon, l'erreur
$\mathrm{MAE}^{W}_i$ entre la courbe vraie et son propre ajustement de Weibull (section 4)
est un plafond de représentation approché pour M3a et M3b : même avec des paramètres parfaits,
leur erreur ne peut descendre en dessous. On le compare à l'erreur de M2, qui prédit les points
directement. Le plafond se calcule sur les courbes seules, sans aucun modèle.

**Plancher d'erreur.**

Pour chaque échantillon de test avec $k_i\ge 2$, la dispersion des prédictions entre photos :

$$\sigma^2_{\mathrm{img},i}=\frac{1}{k_i-1}\sum_{m=1}^{k_i}\left\|\hat P_{im}-\bar{\hat P}_i\right\|^2 .$$

On la compare à l'erreur de prédiction par échantillon. La répétabilité du tamisage lui-même
doit être citée depuis la norme ou la littérature (à sourcer, aucune valeur n'est supposée ici).

## 10. Pilote et règle de décision

Le pilote ne touche ni `val` ni `test` de la partition finale : 40 échantillons tirés dans le
`train` de la partition, découpés en 28 / 12, deux modèles (M1, M2), protocoles A et B.
Il sert à fixer : tuilage et résolution d'entrée, durée réelle d'extraction, faisabilité de M3.

Règle fixée à l'avance (seuil arbitraire, à valider avant gel) :

- si $\rho\ge 0{,}10$ sur le pilote, la thèse est maintenue ;
- sinon, le récit se recentre sur E2 et la discussion du plancher d'erreur, E1 devient une
  vérification courte.

## 11. Reporté au papier complet

Perte sur le simplexe et transport optimal, prédiction conforme par échantillon, effet de la
compression et de la résolution ($n_{px}=d/\Delta$), échelle physique via les images de
calibration (ici seulement pour normaliser M3), audit des raccourcis par sondes linéaires, jeu de Soranzo, sols latéritiques.

## 12. À compléter avant le gel

- [ ] Ouvertures $d_1,\dots,d_N$ et correspondance courbes ↔ identifiants (audit de l'Excel).
- [ ] Résolution des photos et format exact de lecture (taille, orientation).
- [ ] Tuilage et résolution d'entrée (sortie du pilote).
- [ ] Implémentation et tests des métriques (`tests/test_metrics.py` est ignoré tant que la
      phase 5 n'est pas close).
- [ ] Échelle (mm par pixel) de FRDR depuis `images_calibration/` : faisable ou non (section 5).
- [ ] Routine d'ajustement de Weibull et test sur les 321 courbes (aucune ne doit échouer
      sans être signalée).
- [ ] Tag `protocol-v1`.