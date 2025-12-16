"""Module de gestion du pipeline incrémental."""
import pandas as pd
import logging
from pathlib import Path
from typing import Optional, Tuple
from datetime import datetime

from .config import PROCESSED_DIR
from .storage import load_parquet

logger = logging.getLogger(__name__)


class IncrementalProcessor:
    """Gère la détection et le traitement des nouveaux enregistrements."""
    
    # Clés d'identification unique d'un enregistrement
    IDENTIFIER_COLUMNS = ['date', 'latitude', 'longitude']
    
    def __init__(self, processed_dir: Path = PROCESSED_DIR):
        self.processed_dir = processed_dir
        self.existing_data: Optional[pd.DataFrame] = None
        self.existing_file: Optional[Path] = None
    
    def load_latest_data(self) -> Optional[pd.DataFrame]:
        """
        Charge le dernier fichier parquet traité.
        
        Returns:
            DataFrame avec les données existantes, ou None si aucun fichier n'existe
        """
        parquet_files = list(self.processed_dir.glob("meteo_enriched_*.parquet"))
        
        if not parquet_files:
            logger.info("📭 Aucun fichier parquet existant trouvé. Premier run du pipeline.")
            return None
        
        # Trier par date de modification (le plus récent en premier)
        latest_file = max(parquet_files, key=lambda p: p.stat().st_mtime)
        
        try:
            self.existing_data = load_parquet(latest_file)
            self.existing_file = latest_file
            
            # S'assurer que les colonnes d'identification existent
            missing_cols = [col for col in self.IDENTIFIER_COLUMNS if col not in self.existing_data.columns]
            if missing_cols:
                logger.warning(f"⚠️ Colonnes d'identification manquantes dans {latest_file.name}: {missing_cols}")
                return None
            
            logger.info(f"📂 Données existantes chargées: {latest_file.name} ({len(self.existing_data)} enregistrements)")
            return self.existing_data
            
        except Exception as e:
            logger.error(f"❌ Erreur lors du chargement de {latest_file.name}: {e}")
            return None
    
    def identify_new_records(
        self, 
        new_data: pd.DataFrame,
        identifier_columns: list[str] = None
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Identifie les nouveaux enregistrements en comparant avec les données existantes.
        
        Args:
            new_data: DataFrame avec les nouvelles données
            identifier_columns: Colonnes utilisées pour identifier les doublons (par défaut: date, latitude, longitude)
        
        Returns:
            Tuple (new_records, existing_records) où:
            - new_records: DataFrame avec uniquement les nouveaux enregistrements
            - existing_records: DataFrame avec les enregistrements déjà existants
        """
        if identifier_columns is None:
            identifier_columns = self.IDENTIFIER_COLUMNS
        
        # Vérifier que les colonnes d'identification existent dans new_data
        missing_cols = [col for col in identifier_columns if col not in new_data.columns]
        if missing_cols:
            logger.warning(f"⚠️ Colonnes d'identification manquantes dans les nouvelles données: {missing_cols}")
            logger.info("📝 Tous les enregistrements seront traités comme nouveaux.")
            return new_data, pd.DataFrame()
        
        # Si pas de données existantes, tous les enregistrements sont nouveaux
        if self.existing_data is None or len(self.existing_data) == 0:
            logger.info("📝 Aucune donnée existante. Tous les enregistrements sont nouveaux.")
            return new_data, pd.DataFrame()
        
        # Convertir les dates en format comparable si nécessaire
        new_data_clean = new_data.copy()
        existing_data_clean = self.existing_data.copy()
        
        # Normaliser les dates pour la comparaison
        for col in identifier_columns:
            if col == 'date':
                # S'assurer que les dates sont au même format
                if new_data_clean[col].dtype == 'object':
                    new_data_clean[col] = pd.to_datetime(new_data_clean[col])
                if existing_data_clean[col].dtype == 'object':
                    existing_data_clean[col] = pd.to_datetime(existing_data_clean[col])
                
                # Normaliser les dates (enlever heures/minutes pour comparaison)
                new_data_clean[col] = new_data_clean[col].dt.normalize()
                existing_data_clean[col] = existing_data_clean[col].dt.normalize()
            
            # Arrondir latitude/longitude pour éviter les problèmes de précision flottante
            elif col in ['latitude', 'longitude']:
                new_data_clean[col] = new_data_clean[col].round(4)
                existing_data_clean[col] = existing_data_clean[col].round(4)
        
        # Créer une clé composite pour la comparaison
        new_data_clean['_composite_key'] = new_data_clean[identifier_columns].apply(
            lambda row: '_'.join(row.astype(str)), axis=1
        )
        existing_data_clean['_composite_key'] = existing_data_clean[identifier_columns].apply(
            lambda row: '_'.join(row.astype(str)), axis=1
        )
        
        # Identifier les nouveaux enregistrements (ceux qui ne sont pas dans les données existantes)
        existing_keys = set(existing_data_clean['_composite_key'].values)
        new_data_clean['_is_new'] = ~new_data_clean['_composite_key'].isin(existing_keys)
        
        # Séparer nouveaux et existants
        new_records = new_data[new_data_clean['_is_new']].copy()
        existing_records = new_data[~new_data_clean['_is_new']].copy()
        
        # Nettoyer les colonnes temporaires
        new_data_clean = new_data_clean.drop(columns=['_composite_key', '_is_new'], errors='ignore')
        
        logger.info(f"🔍 Analyse incrémentale:")
        logger.info(f"   📊 Total nouveaux enregistrements: {len(new_records)}")
        logger.info(f"   📊 Enregistrements déjà existants: {len(existing_records)}")
        logger.info(f"   📊 Total données existantes: {len(self.existing_data)}")
        
        return new_records, existing_records
    
    def merge_data(
        self,
        new_records: pd.DataFrame,
        keep_existing: bool = True
    ) -> pd.DataFrame:
        """
        Fusionne les nouveaux enregistrements avec les données existantes.
        
        Args:
            new_records: DataFrame avec les nouveaux enregistrements
            keep_existing: Si True, garde les données existantes. Si False, remplace.
        
        Returns:
            DataFrame fusionné
        """
        if self.existing_data is None or len(self.existing_data) == 0:
            logger.info("📝 Aucune donnée existante. Retour des nouveaux enregistrements uniquement.")
            return new_records
        
        if len(new_records) == 0:
            logger.info("📝 Aucun nouvel enregistrement. Retour des données existantes.")
            return self.existing_data
        
        # Fusionner les données
        if keep_existing:
            # Concaténer les nouveaux avec les existants
            merged = pd.concat([self.existing_data, new_records], ignore_index=True)
            logger.info(f"✅ Fusion: {len(self.existing_data)} existants + {len(new_records)} nouveaux = {len(merged)} total")
        else:
            # Remplacer les existants par les nouveaux
            merged = new_records
            logger.info(f"✅ Remplacement: {len(new_records)} nouveaux enregistrements")
        
        # Supprimer les doublons potentiels (au cas où)
        initial_len = len(merged)
        merged = merged.drop_duplicates(subset=self.IDENTIFIER_COLUMNS, keep='last')
        
        if len(merged) < initial_len:
            logger.info(f"🧹 {initial_len - len(merged)} doublons supprimés après fusion")
        
        return merged
    
    def process_incremental(
        self,
        new_data: pd.DataFrame,
        identifier_columns: list[str] = None
    ) -> Tuple[pd.DataFrame, dict]:
        """
        Traite les données de manière incrémentale: charge les existantes, 
        identifie les nouveaux, et fusionne.
        
        Args:
            new_data: DataFrame avec les nouvelles données brutes
            identifier_columns: Colonnes pour identifier les doublons
        
        Returns:
            Tuple (merged_data, stats) où stats contient les statistiques du traitement
        """
        stats = {
            "incremental_mode": False,
            "existing_records_count": 0,
            "new_records_count": 0,
            "existing_records_skipped": 0,
            "total_after_merge": 0
        }
        
        # Charger les données existantes
        existing_data = self.load_latest_data()
        
        if existing_data is None:
            # Pas de données existantes, traitement normal
            stats["incremental_mode"] = False
            stats["new_records_count"] = len(new_data)
            stats["total_after_merge"] = len(new_data)
            return new_data, stats
        
        # Mode incrémental activé
        stats["incremental_mode"] = True
        stats["existing_records_count"] = len(existing_data)
        
        # Identifier les nouveaux enregistrements
        new_records, existing_records = self.identify_new_records(new_data, identifier_columns)
        
        stats["new_records_count"] = len(new_records)
        stats["existing_records_skipped"] = len(existing_records)
        
        # Fusionner
        merged_data = self.merge_data(new_records, keep_existing=True)
        stats["total_after_merge"] = len(merged_data)
        
        return merged_data, stats

