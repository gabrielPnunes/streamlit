"""Leituras locais com cache e tratamento independente por arquivo."""

import hashlib
import json
from pathlib import Path

import streamlit as st
from pyarrow import parquet as pq


@st.cache_data(show_spinner=False, max_entries=24)
def read_artifact(path: Path, version):
    if path.suffix == ".parquet":
        return pq.read_table(path).to_pandas()
    return json.loads(path.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def fingerprint(path: Path, version):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def version(path):
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size


def load(path, *, required_columns=()):
    try:
        record = read_artifact(path, version(path))
        if required_columns and (
            record.empty or not set(required_columns).issubset(record.columns)
        ):
            raise ValueError("schema incompatível")
        return record
    except (OSError, TypeError, ValueError):
        return None
