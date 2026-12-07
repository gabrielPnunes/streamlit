"""Dashboard presidencial, com leituras locais e artefatos estatísticos opcionais."""

import os
from pathlib import Path

import streamlit as st

from dashboard.data import fingerprint, load, version
from dashboard.views.election import attendance, story
from dashboard.views.explorer import explorer
from dashboard.views.geography import show_maps
from dashboard.views.income import income_distribution
from dashboard.views.socio import socioeconomic
from dashboard.views.socio_updated import development, sources
from src.analytics.income_distribution import RUN
from src.settings import load_settings


def main():
    st.set_page_config(page_title="Presidencial 2026 | TSE Analytics", layout="wide")
    st.html(Path(__file__).with_name("style.css"))
    st.html("""
        <header class="tse-banner">
          <h1>Eleições 2026</h1>
          <p>Entenda o que mudou entre o primeiro e o segundo turno.</p>
          <small>Fonte eleitoral: TSE · Brasil e Exterior · Primeiro e segundo turnos de 2026</small>
        </header>
    """)
    with st.expander("Como os resultados foram calculados?", icon=":material/info:"):
        st.markdown(
            "Os totais nacionais incluem o Exterior. As análises socioeconômicas consideram "
            "municípios brasileiros. A participação no total usa todos os votos válidos. "
            "A participação entre finalistas usa apenas os votos de Lula e Flávio. "
            "As taxas de comparecimento e abstenção usam os eleitores aptos em seções instaladas. "
            "Os saldos são diferenças agregadas entre turnos. Eles não permitem rastrear votos individuais."
        )
    try:
        settings = load_settings()
    except ValueError as exc:
        st.error(f"Falha ao ler a configuração. {exc}")
        return

    gold = settings.gold
    default_election = (
        gold if (gold / "resumo_nacional.parquet").is_file() else gold / "runs/etapa03-20261207"
    )
    election = Path(os.getenv("TSE_DASH_ELECTION_DIR", str(default_election)))
    socio_dir = Path(os.getenv("TSE_DASH_SOCIO_DIR", str(gold / "runs/etapa04-20261207")))
    geo_dir = Path(os.getenv("TSE_DASH_GEO_DIR", str(settings.geo / "etapa04-20261207")))

    def election_data(filename, columns):
        return load(election / f"{filename}.parquet", required_columns=columns)

    def municipality_data():
        return election_data("metricas_municipios", ["uf_arquivo", "CD_MUNICIPIO"])

    def socioeconomic_data():
        return load(socio_path, required_columns=["uf_arquivo", "CD_MUNICIPIO", "codigo_ibge"])

    socio_path = socio_dir / "municipios_socioeconomico.parquet"
    profile_dir = Path(
        os.getenv(
            "TSE_DASH_PROFILE_DIR",
            os.getenv("TSE_DASH_SOCIO_DIR", str(gold / "runs/novas-variaveis-20261207")),
        )
    )
    default_analysis = (
        profile_dir
        if os.getenv("TSE_DASH_SOCIO_DIR") and not os.getenv("TSE_DASH_PROFILE_DIR")
        else gold / "runs/reprocessamento-socio-geo-20261207"
    )
    analysis_dir = Path(os.getenv("TSE_DASH_ANALYSIS_DIR", str(default_analysis)))
    income_dir = Path(os.getenv("TSE_DASH_INCOME_DIR", str(gold / "runs" / RUN)))
    income_geo = Path(os.getenv("TSE_DASH_INCOME_GEO_DIR", str(settings.geo / RUN)))

    with st.expander("Bases usadas nesta sessão"):
        st.write(
            {
                "Resultados eleitorais": election.name,
                "Perfil socioeconômico": profile_dir.name,
                "Análise e modelos municipais": analysis_dir.name,
                "Faixas de renda": income_dir.name,
                "Malha eleitoral": geo_dir.name,
            }
        )

    tabs = st.tabs(
        [
            "O que mudou nas eleições?",
            "Como sua região votou?",
            "Quantas pessoas foram votar?",
            "O perfil dos municípios",
            "Consulte os dados",
        ],
        key="navigation",
        on_change="rerun",
    )
    if tabs[0].open or tabs[1].open or tabs[2].open:
        states = election_data("resumo_uf", ["uf_arquivo", "Reducao_Abstencao_pp"])
    if tabs[0].open or tabs[2].open:
        national = election_data("resumo_nacional", ["Validos_2T", "Delta_BN"])

    if tabs[0].open:
        with tabs[0]:
            if national is not None and states is not None:
                story(national.iloc[0], states)
            else:
                st.error(
                    "Falha ao ler o resumo nacional ou estadual. Verifique o diretório eleitoral."
                )
    if tabs[1].open:
        with tabs[1]:
            if states is not None:
                show_maps(states, municipality_data(), socioeconomic_data(), geo_dir)
            else:
                st.info("O mapa eleitoral precisa do resumo estadual.")
    if tabs[2].open:
        with tabs[2]:
            if national is not None and states is not None:
                attendance(national.iloc[0], states, municipality_data())
            else:
                st.info("Indicadores de participação indisponíveis.")
    if tabs[3].open:
        with tabs[3]:
            profile_path = profile_dir / "municipios_socioeconomico.parquet"
            socio = load(profile_path, required_columns=["uf_arquivo", "codigo_ibge"])
            result = load(analysis_dir / "analise_dashboard.json")
            if socio is None or not isinstance(result, dict):
                result = None
            elif result.get("sha256_base") != fingerprint(profile_path, version(profile_path)):
                result = None

            view = st.radio(
                "O que você quer consultar?",
                ["Quartis municipais", "Faixas de renda dos moradores", "IDHM e IFDM"],
                horizontal=True,
                key="socio_income_view",
                help="Quartis agrupam municípios pelo indicador escolhido. Faixas de renda contam moradores.",
            )
            if view == "Faixas de renda dos moradores":
                income_distribution(
                    income_dir,
                    income_geo,
                    analysis_dir=analysis_dir if result and "especificacoes" in result else None,
                )
            elif view == "IDHM e IFDM":
                development(socio)
            else:
                quartiles = None
                if result and "especificacoes" in result:
                    quartiles = load(
                        analysis_dir / "quartis.parquet",
                        required_columns=[
                            "indicador",
                            "grupo",
                            "limite_inferior",
                            "limite_superior",
                            "municipios",
                            "media_pp",
                        ],
                    )
                socioeconomic(socio, result, quartiles)
            sources(socio)
    if tabs[4].open:
        with tabs[4]:
            zones = election_data("metricas_zonas", ["ID_ZONA", "Regiao"])
            explorer(zones, municipality_data(), socioeconomic_data())
