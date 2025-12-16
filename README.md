# Pipeline Open Data - Météo & Géolocalisation

Pipeline d'acquisition, enrichissement et analyse de données météorologiques avec géocodage.

## ✨ Fonctionnalités

- 🔄 **Pipeline incrémental** : Détection automatique des nouveaux enregistrements uniquement
- 📊 **Dashboard de qualité** : Visualisation interactive des métriques avec Streamlit
- 🌍 **Géocodage automatique** : Enrichissement des données avec l'API Adresse
- 📈 **Analyse de qualité** : Scoring automatique et rapports détaillés
- 🔧 **Transformation des données** : Nettoyage, normalisation et déduplication
- 📝 **Rapports automatiques** : Génération de rapports Markdown avec recommandations IA

## 🚀 Installation

```bash
# Installer les dépendances avec uv (recommandé)
uv sync

# Ou avec pip
pip install -e .
```

### Configuration des variables d'environnement

Créez un fichier `.env` à la racine du projet `tp2-pipeline/` avec les variables suivantes :

```env
# .env
# Clé API Gemini (optionnelle) - Pour les recommandations IA dans les rapports de qualité
# Obtenez votre clé sur : https://ai.google.dev/
GEMINI_API_KEY=votre_cle_api_gemini_ici
```

**Note** : La clé API Gemini est optionnelle. Si elle n'est pas fournie, le pipeline fonctionnera normalement mais les recommandations IA ne seront pas générées dans les rapports de qualité.

**Exemple de contenu du fichier `.env`** :

```env
GEMINI_API_KEY=AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
```

## 📊 Utilisation

### Exécuter le pipeline

```bash
# Depuis le répertoire tp2-pipeline
python -m pipeline.main

# Avec options
python -m pipeline.main --max-items 50 --skip-enrichment

# Désactiver le mode incrémental (traiter tous les enregistrements)
python -m pipeline.main --no-incremental
```

### 🔄 Pipeline incrémental

Le pipeline dispose d'une fonctionnalité de **détection incrémentale** activée par défaut :

#### Fonctionnement

- **Détection automatique** : Le pipeline charge automatiquement le dernier fichier parquet traité
- **Identification des nouveaux enregistrements** : Compare les nouvelles données avec les existantes en utilisant la combinaison `date`, `latitude`, `longitude` comme identifiant unique
- **Traitement sélectif** : Ne traite (enrichissement, transformation) que les nouveaux enregistrements
- **Fusion intelligente** : Fusionne automatiquement les nouveaux enregistrements avec les données existantes avant le stockage final

#### Avantages

✅ **Gain de temps** : Évite de retraiter les données déjà présentes  
✅ **Économie de ressources** : Réduit les appels API inutiles (géocodage)  
✅ **Données à jour** : Ajout progressif des nouveaux enregistrements  
✅ **Logs détaillés** : Statistiques sur les nouveaux vs existants dans les logs

#### Désactiver le mode incrémental

Pour traiter tous les enregistrements (même ceux déjà présents), utilisez l'option `--no-incremental` :

```bash
python -m pipeline.main --no-incremental
```

### Lancer le dashboard de qualité

```bash
# Depuis le répertoire tp2-pipeline
# Installer streamlit avec uv (si nécessaire)
uv pip install streamlit

# Lancer le dashboard avec uv
uv run streamlit run dashboard.py
```

Le dashboard sera accessible à l'adresse `http://localhost:8501`

## 📁 Structure

- `pipeline/` : Code source du pipeline
  - `fetchers/` : Modules d'acquisition de données
  - `quality.py` : Analyse de qualité
  - `transformer.py` : Transformation des données
  - `enricher.py` : Enrichissement géographique
  - `incremental.py` : Détection et traitement incrémental des nouveaux enregistrements
- `data/` : Données générées
  - `raw/` : Données brutes (JSON)
  - `processed/` : Données traitées (Parquet)
  - `reports/` : Rapports de qualité (Markdown)
- `dashboard.py` : Dashboard Streamlit de visualisation

## 📈 Dashboard

Le dashboard Streamlit permet de visualiser :
- 📊 Métriques globales de qualité
- 📋 Analyse des valeurs manquantes
- 🌍 Statistiques de géocodage
- 📈 Graphiques interactifs (gauges, barres, histogrammes)

