#!/usr/bin/env python3
"""Dashboard Streamlit pour visualiser les métriques de qualité des données."""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from datetime import datetime
import sys

# Ajouter le répertoire parent au path pour les imports
sys.path.insert(0, str(Path(__file__).parent))

from pipeline.quality import QualityAnalyzer
from pipeline.config import PROCESSED_DIR, REPORTS_DIR, QUALITY_THRESHOLDS
from pipeline.models import QualityMetrics

# Configuration de la page
st.set_page_config(
    page_title="Dashboard Qualité des Données",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Styles CSS personnalisés
st.markdown("""
    <style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .grade-A { color: #00cc00; font-weight: bold; font-size: 2em; }
    .grade-B { color: #66cc00; font-weight: bold; font-size: 2em; }
    .grade-C { color: #ffcc00; font-weight: bold; font-size: 2em; }
    .grade-D { color: #ff6600; font-weight: bold; font-size: 2em; }
    .grade-F { color: #cc0000; font-weight: bold; font-size: 2em; }
    </style>
""", unsafe_allow_html=True)


def get_latest_parquet_file() -> Path:
    """Récupère le fichier parquet le plus récent."""
    parquet_files = list(PROCESSED_DIR.glob("*.parquet"))
    if not parquet_files:
        return None
    return max(parquet_files, key=lambda p: p.stat().st_mtime)


def load_data(file_path: Path) -> pd.DataFrame:
    """Charge les données depuis un fichier parquet."""
    return pd.read_parquet(file_path)


def get_grade_color(grade: str) -> str:
    """Retourne la couleur associée à une note."""
    colors = {
        'A': '#00cc00',
        'B': '#66cc00',
        'C': '#ffcc00',
        'D': '#ff6600',
        'F': '#cc0000'
    }
    return colors.get(grade, '#666666')


def create_gauge_chart(value: float, max_value: float, title: str, threshold: float = None) -> go.Figure:
    """Crée un graphique en jauge (gauge) pour une métrique."""
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=value,
        domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': title},
        delta={'reference': threshold * 100 if threshold else max_value},
        gauge={
            'axis': {'range': [None, max_value]},
            'bar': {'color': "darkblue"},
            'steps': [
                {'range': [0, max_value * 0.7], 'color': "lightgray"},
                {'range': [max_value * 0.7, max_value], 'color': "gray"}
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': threshold * 100 if threshold else max_value * 0.8
            }
        }
    ))
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
    return fig


def main():
    """Fonction principale du dashboard."""
    st.title("📊 Dashboard de Qualité des Données")
    st.markdown("---")
    
    # Sidebar pour la sélection du fichier
    st.sidebar.header("📁 Sélection des données")
    
    # Récupérer tous les fichiers parquet disponibles
    parquet_files = list(PROCESSED_DIR.glob("*.parquet"))
    
    if not parquet_files:
        st.error(f"❌ Aucun fichier parquet trouvé dans {PROCESSED_DIR}")
        st.info("💡 Exécutez d'abord le pipeline pour générer des données.")
        return
    
    # Sélection du fichier
    file_options = {f.name: f for f in sorted(parquet_files, key=lambda p: p.stat().st_mtime, reverse=True)}
    selected_file_name = st.sidebar.selectbox(
        "Choisir un fichier",
        options=list(file_options.keys()),
        index=0
    )
    
    selected_file = file_options[selected_file_name]
    st.sidebar.info(f"📄 Fichier sélectionné:\n{selected_file_name}")
    st.sidebar.caption(f"Modifié le: {datetime.fromtimestamp(selected_file.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Chargement des données
    try:
        df = load_data(selected_file)
        st.sidebar.success(f"✅ {len(df)} enregistrements chargés")
    except Exception as e:
        st.error(f"❌ Erreur lors du chargement: {e}")
        return
    
    # Analyse de qualité
    with st.spinner("🔄 Analyse de la qualité en cours..."):
        analyzer = QualityAnalyzer(df)
        metrics = analyzer.analyze()
    
    # === SECTION 1: Vue d'ensemble ===
    st.header("🎯 Vue d'ensemble")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        grade_color = get_grade_color(metrics.quality_grade)
        st.markdown(f'<div class="grade-{metrics.quality_grade}">Note: {metrics.quality_grade}</div>', unsafe_allow_html=True)
        st.caption("Note globale de qualité")
    
    with col2:
        st.metric(
            "Total enregistrements",
            f"{metrics.total_records:,}",
            delta=f"{metrics.valid_records} valides"
        )
    
    with col3:
        completeness_pct = metrics.completeness_score * 100
        completeness_threshold = QUALITY_THRESHOLDS["completeness_min"] * 100
        st.metric(
            "Complétude",
            f"{completeness_pct:.1f}%",
            delta=f"{'✅' if completeness_pct >= completeness_threshold else '⚠️'} Seuil: {completeness_threshold:.0f}%"
        )
    
    with col4:
        duplicates_threshold = QUALITY_THRESHOLDS["duplicates_max_pct"]
        st.metric(
            "Doublons",
            f"{metrics.duplicates_pct:.1f}%",
            delta=f"{'✅' if metrics.duplicates_pct <= duplicates_threshold else '⚠️'} Seuil: ≤{duplicates_threshold:.0f}%"
        )
    
    # === SECTION 2: Métriques détaillées ===
    st.header("📈 Métriques détaillées")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Jauge de complétude
        completeness_pct = metrics.completeness_score * 100
        completeness_threshold = QUALITY_THRESHOLDS["completeness_min"] * 100
        fig_completeness = create_gauge_chart(
            completeness_pct,
            100,
            "Complétude (%)",
            threshold=completeness_threshold
        )
        st.plotly_chart(fig_completeness, use_container_width=True)
    
    with col2:
        # Jauge de doublons (inversée - moins c'est mieux)
        # Score inversé: 100% - (doublons * 2) pour avoir un score où 100% = 0% doublons
        duplicates_score = max(0, 100 - metrics.duplicates_pct * 2)  # Score inversé
        duplicates_threshold = 100 - (QUALITY_THRESHOLDS["duplicates_max_pct"] * 2)
        fig_duplicates = create_gauge_chart(
            duplicates_score,
            100,
            "Qualité (sans doublons)",
            threshold=duplicates_threshold
        )
        st.plotly_chart(fig_duplicates, use_container_width=True)
    
    with col3:
        # Jauge de géocodage
        if metrics.geocoding_success_rate > 0:
            geocoding_threshold = 50  # 50% de taux de succès minimum
            fig_geocoding = create_gauge_chart(
                metrics.geocoding_success_rate,
                100,
                "Géocodage réussi (%)",
                threshold=geocoding_threshold
            )
            st.plotly_chart(fig_geocoding, use_container_width=True)
        else:
            st.info("ℹ️ Pas de données de géocodage disponibles")
    
    # === SECTION 3: Valeurs manquantes ===
    st.header("📋 Analyse des valeurs manquantes")
    
    # Préparer les données pour le graphique
    null_data = []
    for col, count in sorted(metrics.null_counts.items(), key=lambda x: x[1], reverse=True):
        if count > 0:  # Afficher seulement les colonnes avec des valeurs nulles
            pct = (count / metrics.total_records * 100) if metrics.total_records > 0 else 0
            null_data.append({
                'Colonne': col,
                'Valeurs nulles': count,
                'Pourcentage': pct
            })
    
    if null_data:
        null_df = pd.DataFrame(null_data)
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Graphique en barres
            fig = px.bar(
                null_df,
                x='Colonne',
                y='Pourcentage',
                title="Pourcentage de valeurs nulles par colonne",
                labels={'Pourcentage': 'Pourcentage (%)', 'Colonne': 'Colonne'},
                color='Pourcentage',
                color_continuous_scale='Reds'
            )
            fig.update_layout(height=400, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Détails")
            st.dataframe(
                null_df,
                use_container_width=True,
                hide_index=True
            )
    else:
        st.success("✅ Aucune valeur manquante détectée dans le dataset!")
    
    # === SECTION 4: Statistiques de géocodage ===
    if 'geocoding_score' in df.columns and metrics.geocoding_success_rate > 0:
        st.header("🌍 Statistiques de géocodage")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Distribution des scores de géocodage
            valid_scores = df[df['geocoding_score'].notna()]['geocoding_score']
            if len(valid_scores) > 0:
                fig = px.histogram(
                    valid_scores,
                    nbins=20,
                    title="Distribution des scores de géocodage",
                    labels={'value': 'Score de géocodage', 'count': 'Nombre'},
                    color_discrete_sequence=['#1f77b4']
                )
                fig.add_vline(
                    x=0.5,
                    line_dash="dash",
                    line_color="red",
                    annotation_text="Seuil: 0.5"
                )
                st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Métriques")
            st.metric("Score moyen", f"{metrics.avg_geocoding_score:.3f}")
            st.metric("Taux de succès", f"{metrics.geocoding_success_rate:.1f}%")
            
            # Répartition par qualité
            if len(valid_scores) > 0:
                excellent = (valid_scores >= 0.9).sum()
                good = ((valid_scores >= 0.7) & (valid_scores < 0.9)).sum()
                acceptable = ((valid_scores >= 0.5) & (valid_scores < 0.7)).sum()
                poor = (valid_scores < 0.5).sum()
                
                quality_dist = pd.DataFrame({
                    'Qualité': ['Excellent (≥0.9)', 'Bon (0.7-0.9)', 'Acceptable (0.5-0.7)', 'Faible (<0.5)'],
                    'Nombre': [excellent, good, acceptable, poor]
                })
                
                fig_pie = px.pie(
                    quality_dist,
                    values='Nombre',
                    names='Qualité',
                    title="Répartition par qualité de géocodage"
                )
                st.plotly_chart(fig_pie, use_container_width=True)
    
    # === SECTION 5: Résumé textuel ===
    st.header("📝 Résumé")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("✅ Points positifs")
        positives = []
        completeness_threshold = QUALITY_THRESHOLDS["completeness_min"]
        duplicates_threshold = QUALITY_THRESHOLDS["duplicates_max_pct"]
        geocoding_score_threshold = QUALITY_THRESHOLDS["geocoding_score_min"]
        
        if metrics.completeness_score >= completeness_threshold:
            positives.append(f"✅ Complétude excellente ({metrics.completeness_score * 100:.1f}%)")
        if metrics.duplicates_pct <= duplicates_threshold:
            positives.append(f"✅ Taux de doublons acceptable ({metrics.duplicates_pct:.1f}%)")
        if metrics.geocoding_success_rate >= 50:
            positives.append(f"✅ Géocodage performant ({metrics.geocoding_success_rate:.1f}%)")
        if metrics.avg_geocoding_score >= geocoding_score_threshold:
            positives.append(f"✅ Score de géocodage moyen élevé ({metrics.avg_geocoding_score:.2f})")
        
        if positives:
            for item in positives:
                st.success(item)
        else:
            st.info("Aucun point positif particulier à signaler")
    
    with col2:
        st.subheader("⚠️ Points d'attention")
        warnings = []
        completeness_threshold = QUALITY_THRESHOLDS["completeness_min"]
        duplicates_threshold = QUALITY_THRESHOLDS["duplicates_max_pct"]
        geocoding_score_threshold = QUALITY_THRESHOLDS["geocoding_score_min"]
        
        if metrics.completeness_score < completeness_threshold:
            warnings.append(f"⚠️ Complétude insuffisante ({metrics.completeness_score * 100:.1f}% < {completeness_threshold * 100:.0f}%)")
        if metrics.duplicates_pct > duplicates_threshold:
            warnings.append(f"⚠️ Trop de doublons ({metrics.duplicates_pct:.1f}% > {duplicates_threshold:.0f}%)")
        if metrics.geocoding_success_rate < 50 and metrics.geocoding_success_rate > 0:
            warnings.append(f"⚠️ Taux de géocodage faible ({metrics.geocoding_success_rate:.1f}% < 50%)")
        if metrics.avg_geocoding_score < geocoding_score_threshold and metrics.avg_geocoding_score > 0:
            warnings.append(f"⚠️ Score de géocodage moyen faible ({metrics.avg_geocoding_score:.2f} < {geocoding_score_threshold:.1f})")
        
        if warnings:
            for item in warnings:
                st.warning(item)
        else:
            st.success("Aucun point d'attention particulier")
    
    # Conclusion
    st.markdown("---")
    conclusion_status = "✅ **Dataset acceptable** pour l'analyse" if metrics.is_acceptable else "⚠️ **Dataset nécessite des corrections** avant utilisation"
    st.markdown(f"### {conclusion_status}")
    
    # Footer
    st.markdown("---")
    st.caption(f"📊 Dashboard généré le {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Pipeline Open Data")


if __name__ == "__main__":
    main()

