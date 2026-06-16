"""Streamlit UI.

Pick a sample bundle (or upload a .zip bundle / single .pdf), run the
examination pipeline in-process, and view the decision, findings, metrics, and
downloadable artifacts. Pure Python — no separate API server needed.

Run from the repo root:
    streamlit run app/ui/streamlit_app.py
"""

from __future__ import annotations

import sys
import tempfile
import zipfile
from pathlib import Path

# Ensure the repo root is importable when launched via `streamlit run`.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.pipeline import run_pipeline  # noqa: E402

st.set_page_config(page_title="Intelligent Trade Finance", layout="wide")

_ACTION_STYLE = {
    "honour": ("✅", st.success),
    "refuse": ("⛔", st.error),
    "escalate": ("⚠️", st.warning),
    "manual_review": ("🔎", st.info),
}


def _find_bundle_root(extracted: Path) -> Path:
    if (extracted / "manifest.yaml").exists():
        return extracted
    for sub in extracted.iterdir():
        if sub.is_dir() and (sub / "manifest.yaml").exists():
            return sub
    pdfs = list(extracted.rglob("*.pdf"))
    return pdfs[0].parent if pdfs else extracted


def _list_sample_bundles() -> list[str]:
    base = ROOT / "tests" / "bundles"
    if not base.exists():
        return []
    return sorted(str(p) for p in base.iterdir() if p.is_dir())


def main() -> None:
    st.title("Intelligent Trade Finance — Document Examination")

    settings = get_settings()
    with st.sidebar:
        st.subheader("Configuration")
        st.write(f"**LLM assist:** {'on' if settings.use_llm else 'off (rules-only)'}")
        st.write(f"**OCR engine:** {settings.ocr_engine}")
        st.caption("Decisions are rule-based and deterministic. The LLM only assists "
                   "extraction/flagging/narration when enabled.")

    st.markdown("### 1. Choose input")
    samples = _list_sample_bundles()
    mode = st.radio("Input source", ["Sample bundle", "Upload (.zip or .pdf)"], horizontal=True)

    target: str | None = None
    if mode == "Sample bundle":
        if samples:
            target = st.selectbox("Sample bundle", samples)
        else:
            st.warning("No sample bundles found. Run: python samples/make_sample_bundle.py")
    else:
        uploaded = st.file_uploader("Upload a Trade Bundle (.zip) or a single L/C (.pdf)",
                                    type=["zip", "pdf"])
        if uploaded is not None:
            tmp = Path(tempfile.mkdtemp())
            if uploaded.name.lower().endswith(".zip"):
                zpath = tmp / "bundle.zip"
                zpath.write_bytes(uploaded.getvalue())
                ex = tmp / "bundle"
                ex.mkdir()
                with zipfile.ZipFile(zpath) as zf:
                    zf.extractall(ex)
                target = str(_find_bundle_root(ex))
            else:
                fpath = tmp / uploaded.name
                fpath.write_bytes(uploaded.getvalue())
                target = str(fpath)
            st.caption(f"Resolved input: {target}")

    st.markdown("### 2. Run examination")
    if st.button("Run pipeline", type="primary", disabled=target is None):
        with st.spinner("Examining documents…"):
            st.session_state["state"] = run_pipeline(target)

    state = st.session_state.get("state")
    if not state:
        return

    decision = state.get("final_decision", {})
    action = decision.get("action", "unknown")
    icon, renderer = _ACTION_STYLE.get(action, ("•", st.info))
    st.markdown("### 3. Decision")
    renderer(f"{icon}  **{action.upper()}** — {decision.get('rationale', '')}")
    if state.get("route") and state["route"] != "continue":
        st.caption(f"Routed via: {state['route']}")

    metrics = decision.get("metrics", {})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Documents", metrics.get("documents_processed", 0))
    c2.metric("Fields", metrics.get("fields_extracted", 0))
    c3.metric("Discrepancies", metrics.get("discrepancy_count", 0))
    c4.metric("Sanctions hits", metrics.get("sanctions_hit_count", 0))

    findings = decision.get("findings", state.get("findings", []))
    st.markdown(f"#### Findings ({len(findings)})")
    if findings:
        st.dataframe(
            [{"severity": f["severity"], "type": f["type"], "title": f["title"],
              "description": f["description"]} for f in findings],
            use_container_width=True, hide_index=True,
        )
    else:
        st.write("No discrepancies found.")

    # Artifacts
    run_dir = Path(state["run_dir"])
    st.markdown("### 4. Artifacts")
    files = sorted([p for p in run_dir.rglob("*") if p.is_file()])
    cols = st.columns(3)
    for i, fpath in enumerate(files):
        rel = fpath.relative_to(run_dir)
        cols[i % 3].download_button(
            label=str(rel), data=fpath.read_bytes(),
            file_name=fpath.name, key=f"dl_{rel}",
        )

    # Inline preview of the run report
    report = run_dir / "reports" / "run_report.md"
    if report.exists():
        with st.expander("Run report", expanded=True):
            st.markdown(report.read_text(encoding="utf-8"))


main()
