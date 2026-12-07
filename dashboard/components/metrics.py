"""Formatação e gráficos compartilhados pelo painel."""

import pandas as pd
import streamlit as st

RED = "#D62728"
BLUE = "#1F77B4"
GRAY = "#94A3B8"
TEAL = "#0D9488"
SLATE = "#475569"
LIGHT = "#E0E0E0"
CANDIDATES = {"Lula": RED, "Flávio": BLUE}


def number(value, digits=0, signed=False):
    if pd.isna(value):
        return "—"
    return f"{value:{'+' if signed else ''},.{digits}f}".translate(str.maketrans(",.", ".,"))


def cards(values):
    for col, (label, value, caption) in zip(st.columns(len(values)), values, strict=True):
        col.metric(label, value)
        if caption:
            col.caption(caption)


def chart(fig, key, **kwargs):
    margin = {"t": 52, "b": 45, "l": 18, "r": 24} | fig.layout.margin.to_plotly_json()
    fig.update_layout(
        template="plotly_white",
        separators=",.",
        font={"color": "#1E293B", "size": 14},
        margin=margin,
        legend_title_text="",
        hoverlabel={"namelength": -1},
    )
    return st.plotly_chart(
        fig, key=key, config={"displaylogo": False, "scrollZoom": False}, **kwargs
    )
