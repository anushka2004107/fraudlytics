from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.app_db import (
    authenticate_user,
    create_user,
    init_db,
    list_analysis_runs,
    save_analysis_run,
)
from src.fraud_pipeline import (
    DEFAULT_DATA_PATH,
    DEFAULT_MODEL_PATH,
    artifact_summary,
    load_data,
    load_model_artifact,
    prepare_features,
    score_transaction,
    score_transactions_batch,
)

st.set_page_config(
    page_title="Fraud Detection Monitor",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)


APP_CSS = """
<style>
    .stApp {
        background:
            radial-gradient(circle at top left, rgba(10, 132, 255, 0.18), transparent 28%),
            radial-gradient(circle at top right, rgba(255, 107, 53, 0.16), transparent 24%),
            linear-gradient(180deg, #09111f 0%, #0d1422 48%, #0f1728 100%);
    }
    .hero-card, .panel-card, .status-card {
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 24px;
        padding: 1.2rem 1.25rem;
        background: rgba(8, 13, 24, 0.78);
        box-shadow: 0 18px 60px rgba(0, 0, 0, 0.22);
        backdrop-filter: blur(10px);
    }
    .hero-title {
        font-size: 3rem;
        font-weight: 800;
        line-height: 1.05;
        margin-bottom: 0.35rem;
        color: #f8fafc;
    }
    .hero-copy {
        color: #cbd5e1;
        font-size: 1.05rem;
        max-width: 760px;
    }
    .pill {
        display: inline-block;
        padding: 0.35rem 0.75rem;
        border-radius: 999px;
        margin-right: 0.45rem;
        margin-top: 0.55rem;
        font-size: 0.85rem;
        background: rgba(255, 255, 255, 0.06);
        color: #dbeafe;
        border: 1px solid rgba(255, 255, 255, 0.08);
    }
    .metric-card {
        border-radius: 20px;
        padding: 1rem 1.1rem;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.06);
        min-height: 122px;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #94a3b8;
        margin-bottom: 0.45rem;
    }
    .metric-value {
        font-size: 2.1rem;
        font-weight: 700;
        color: #f8fafc;
    }
    .metric-note {
        font-size: 0.9rem;
        color: #cbd5e1;
        margin-top: 0.35rem;
    }
    .status-card {
        padding: 1.15rem 1.25rem;
        margin-bottom: 0.85rem;
    }
    .status-label {
        font-size: 0.85rem;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #bfdbfe;
        margin-bottom: 0.35rem;
    }
    .status-value {
        font-size: 1.8rem;
        font-weight: 800;
        color: #ffffff;
        margin-bottom: 0.25rem;
    }
    .status-copy {
        color: #dbeafe;
        font-size: 0.95rem;
    }
</style>
"""


@st.cache_resource
def get_artifact(model_path: str | Path):
    return load_model_artifact(model_path)


@st.cache_data
def get_dataset_bundle(data_path: str | Path) -> tuple[pd.DataFrame, pd.Series]:
    df = load_data(data_path)
    X, y = prepare_features(df)
    return X, y


def initialize_app() -> None:
    init_db()
    if "user" not in st.session_state:
        st.session_state["user"] = None


def initialize_transaction_state(feature_frame: pd.DataFrame) -> None:
    if "transaction" not in st.session_state:
        st.session_state["transaction"] = feature_frame.iloc[0].to_dict()
    if "selected_row" not in st.session_state:
        st.session_state["selected_row"] = 0


def render_auth_screen() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)
    st.markdown(
        """
        <div class="hero-card">
            <div class="hero-title">Fraud Analytics Workspace</div>
            <div class="hero-copy">
                Create an account, sign in, upload transaction files, and compare fraud-rate patterns across your saved analyses.
            </div>
            <div class="pill">Multi-user login</div>
            <div class="pill">CSV upload and scoring</div>
            <div class="pill">Fraud-rate comparison</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    login_tab, signup_tab = st.tabs(["Login", "Create account"])

    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", use_container_width=True)
            if submitted:
                user = authenticate_user(username, password)
                if user is None:
                    st.error("Invalid username or password.")
                else:
                    st.session_state["user"] = user
                    st.success("Logged in successfully.")
                    st.rerun()

    with signup_tab:
        with st.form("signup_form"):
            username = st.text_input("New username")
            password = st.text_input("New password", type="password")
            submitted = st.form_submit_button("Create account", use_container_width=True)
            if submitted:
                ok, message = create_user(username, password)
                if ok:
                    st.success(message)
                else:
                    st.error(message)


def render_user_sidebar() -> None:
    user = st.session_state["user"]
    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**Signed in as:** `{user['username']}`")
    if st.sidebar.button("Log out", use_container_width=True):
        st.session_state["user"] = None
        for key in ["transaction", "selected_row", "latest_batch_results", "latest_upload_name"]:
            st.session_state.pop(key, None)
        st.rerun()


def load_row(feature_frame: pd.DataFrame, row_index: int) -> None:
    st.session_state["selected_row"] = int(row_index)
    st.session_state["transaction"] = feature_frame.iloc[int(row_index)].to_dict()


def render_sidebar_controls(feature_frame: pd.DataFrame, target: pd.Series) -> None:
    st.sidebar.markdown("## Scenario Lab")
    st.sidebar.caption("Switch between real transactions or manually adjust features for your demo.")

    selected_row = st.sidebar.number_input(
        "Dataset row",
        min_value=0,
        max_value=len(feature_frame) - 1,
        value=int(st.session_state.get("selected_row", 0)),
        step=1,
    )
    if st.sidebar.button("Load selected row", use_container_width=True):
        load_row(feature_frame, int(selected_row))

    normal_index = int(target[target == 0].sample(1, random_state=11).index[0])
    fraud_index = int(target[target == 1].sample(1, random_state=17).index[0])

    quick_col1, quick_col2 = st.sidebar.columns(2)
    if quick_col1.button("Normal example", use_container_width=True):
        load_row(feature_frame, normal_index)
    if quick_col2.button("Fraud example", use_container_width=True):
        load_row(feature_frame, fraud_index)

    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Tip: use the fraud example button for a better portfolio screenshot with a higher risk score."
    )


def render_feature_editor(feature_frame: pd.DataFrame) -> dict[str, float]:
    base_transaction = st.session_state["transaction"]
    seeded_frame = feature_frame.assign(**base_transaction)
    defaults = seeded_frame.median(numeric_only=True)
    transaction: dict[str, float] = {}

    with st.expander("Edit transaction features", expanded=False):
        st.caption("You can keep a real transaction loaded or fine-tune the values manually.")

        focus_cols = st.columns(4)
        for idx, feature in enumerate(["Time", "Amount", "Hour", "LogAmount"]):
            if feature not in feature_frame.columns:
                continue
            series = feature_frame[feature]
            current_value = float(base_transaction.get(feature, defaults.get(feature, 0.0)))
            min_value = float(series.min())
            max_value = float(series.max())
            min_value = min(min_value, current_value)
            max_value = max(max_value, current_value)
            transaction[feature] = focus_cols[idx % 4].number_input(
                feature,
                value=current_value,
                min_value=min_value,
                max_value=max_value,
                step=float(max(series.std() / 10, 0.01)),
            )

        st.markdown("**PCA transaction signature**")
        pca_features = [col for col in feature_frame.columns if col.startswith("V")]
        for start in range(0, len(pca_features), 4):
            cols = st.columns(4)
            for offset, feature in enumerate(pca_features[start : start + 4]):
                series = feature_frame[feature]
                current_value = float(base_transaction.get(feature, defaults.get(feature, 0.0)))
                min_value = float(series.quantile(0.01))
                max_value = float(series.quantile(0.99))
                min_value = min(min_value, current_value)
                max_value = max(max_value, current_value)
                transaction[feature] = cols[offset].number_input(
                    feature,
                    value=current_value,
                    min_value=min_value,
                    max_value=max_value,
                    step=float(max(series.std() / 20, 0.001)),
                    format="%.6f",
                )
    return transaction


def render_hero(summary: dict[str, object]) -> None:
    metadata = summary["metadata"]
    train_shape = metadata["train_shape"]
    class_balance = metadata["class_balance"]
    normal_count = int(class_balance.get(0, class_balance.get("0", 0)))
    fraud_count = int(class_balance.get(1, class_balance.get("1", 0)))
    total_rows = normal_count + fraud_count
    fraud_rate = (fraud_count / total_rows * 100) if total_rows else 0.0

    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-title">Real-Time Credit Card Fraud Detection</div>
            <div class="hero-copy">
                An interview-ready monitoring dashboard for scoring transactions with an imbalanced-learning model,
                tuned threshold, and analyst-facing feature explanations.
            </div>
            <div class="pill">Model: {summary['model_name']}</div>
            <div class="pill">Train rows: {train_shape[0]:,}</div>
            <div class="pill">Fraud rate: {fraud_rate:.3f}%</div>
            <div class="pill">Threshold tuned for F1</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str, note: str) -> None:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-note">{note}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def risk_profile(probability: float, threshold: float) -> tuple[str, str]:
    if probability >= threshold:
        return "High Risk", "This transaction crosses the decision threshold and should be flagged for review."
    if probability >= threshold * 0.5:
        return "Watchlist", "This transaction does not cross the alert threshold, but it deserves closer monitoring."
    return "Low Risk", "This transaction looks normal under the current model and threshold."


def render_status_panel(probability: float, threshold: float) -> None:
    label, copy = risk_profile(probability, threshold)
    gap = probability - threshold
    st.markdown(
        f"""
        <div class="status-card">
            <div class="status-label">Decision status</div>
            <div class="status-value">{label}</div>
            <div class="status-copy">{copy}</div>
            <div class="status-copy" style="margin-top:0.5rem;">Probability minus threshold: {gap:+.4f}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_model_snapshot(summary: dict[str, object]) -> None:
    metadata = summary["metadata"]
    metrics = summary["test_metrics_tuned"]
    class_balance = metadata["class_balance"]
    normal_count = int(class_balance.get(0, class_balance.get("0", 0)))
    fraud_count = int(class_balance.get(1, class_balance.get("1", 0)))
    total_rows = normal_count + fraud_count
    fraud_rate = (fraud_count / total_rows * 100) if total_rows else 0.0

    st.markdown('<div class="panel-card">', unsafe_allow_html=True)
    st.subheader("Model Snapshot")
    top = st.columns(2)
    top[0].metric("Selected model", summary["model_name"])
    top[1].metric("Optimized threshold", f"{summary['threshold']:.4f}")

    second = st.columns(3)
    second[0].metric("PR AUC", f"{metrics['pr_auc']:.4f}")
    second[1].metric("Recall", f"{metrics['recall']:.4f}")
    second[2].metric("F1", f"{metrics['f1']:.4f}")

    st.caption(
        f"Dataset fraud rate: {fraud_rate:.3f}% | Train rows: {metadata['train_shape'][0]:,} | Test rows: {metadata['test_shape'][0]:,}"
    )

    with st.expander("Show full metrics and model metadata", expanded=False):
        st.json(summary)
    st.markdown("</div>", unsafe_allow_html=True)


def render_contribution_tables(result: dict[str, object]) -> None:
    top_features = pd.DataFrame(result["explanation"]["top_features"])
    top_positive = pd.DataFrame(result["explanation"]["top_positive"])
    top_negative = pd.DataFrame(result["explanation"]["top_negative"])

    st.subheader("Feature Explanation")
    st.caption("Positive contributions push the score toward fraud. Negative contributions pull it back toward normal.")

    if not top_features.empty:
        chart_frame = top_features[["feature", "contribution"]].set_index("feature")
        st.bar_chart(chart_frame, height=320)
        st.dataframe(top_features, use_container_width=True, hide_index=True)

    left, right = st.columns(2)
    with left:
        st.markdown("**Risk-increasing features**")
        st.dataframe(top_positive, use_container_width=True, hide_index=True)
    with right:
        st.markdown("**Risk-reducing features**")
        st.dataframe(top_negative, use_container_width=True, hide_index=True)


def render_batch_scoring_panel(
    feature_frame: pd.DataFrame,
    artifact: dict[str, object],
    user_id: int,
) -> None:
    st.markdown('<div class="panel-card">', unsafe_allow_html=True)
    st.subheader("Bulk Transaction Scoring")
    st.caption(
        "Upload a CSV with raw Kaggle-style columns such as `Time`, `Amount`, and `V1` to `V28`. The app will auto-create `Hour` and `LogAmount` when possible."
    )

    template = feature_frame.head(5).copy()
    template_csv = template.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download sample upload template",
        data=template_csv,
        file_name="fraud_scoring_template.csv",
        mime="text/csv",
        use_container_width=True,
    )

    uploaded_file = st.file_uploader(
        "Upload transaction CSV",
        type=["csv"],
        help="Use the same feature layout as the model input columns.",
    )

    if uploaded_file is not None:
        uploaded_df = pd.read_csv(uploaded_file)
        st.session_state["latest_upload_name"] = uploaded_file.name
        st.write("Preview")
        st.dataframe(uploaded_df.head(10), use_container_width=True, hide_index=True)

        include_reasons = st.checkbox("Include top reason features", value=True)
        scored_df = score_transactions_batch(
            uploaded_df,
            artifact,
            include_explanations=include_reasons,
        )

        engineered_note = scored_df["engineered_columns"].iloc[0] if "engineered_columns" in scored_df.columns else "None"
        missing_note = scored_df["missing_model_columns"].iloc[0] if "missing_model_columns" in scored_df.columns else "None"
        note_cols = st.columns(2)
        note_cols[0].info(f"Auto-created columns: {engineered_note}")
        note_cols[1].warning(f"Missing model columns filled with 0.0: {missing_note}")

        score_cols = [
            col
            for col in [
                "fraud_probability",
                "decision_threshold",
                "prediction",
                "predicted_label",
                "risk_band",
                "top_reason_features",
                "engineered_columns",
                "missing_model_columns",
            ]
            if col in scored_df.columns
        ]
        preview_cols = score_cols + [col for col in uploaded_df.columns[: min(5, len(uploaded_df.columns))]]
        st.write("Scored results")
        st.dataframe(scored_df[preview_cols].head(25), use_container_width=True, hide_index=True)

        high_risk_count = int((scored_df["predicted_label"] == "Fraud").sum())
        watchlist_count = int((scored_df["risk_band"] == "Watchlist").sum())
        normal_count = int((scored_df["risk_band"] == "Low Risk").sum())

        metric_cols = st.columns(3)
        metric_cols[0].metric("High risk", f"{high_risk_count}")
        metric_cols[1].metric("Watchlist", f"{watchlist_count}")
        metric_cols[2].metric("Low risk", f"{normal_count}")

        predicted_fraud_rate = float((scored_df["predicted_label"] == "Fraud").mean() * 100)
        avg_probability = float(scored_df["fraud_probability"].mean() * 100)
        extra_cols = st.columns(2)
        extra_cols[0].metric("Predicted fraud rate", f"{predicted_fraud_rate:.2f}%")
        extra_cols[1].metric("Average fraud probability", f"{avg_probability:.2f}%")

        if "Class" in scored_df.columns:
            actual_rate = float((pd.to_numeric(scored_df["Class"], errors="coerce").fillna(0) == 1).mean() * 100)
            st.info(f"Actual fraud rate in uploaded file: {actual_rate:.2f}%")

        st.session_state["latest_batch_results"] = scored_df.copy()

        st.download_button(
            "Download scored results",
            data=scored_df.to_csv(index=False).encode("utf-8"),
            file_name="fraud_scoring_results.csv",
            mime="text/csv",
            use_container_width=True,
        )

        if st.button("Save this analysis to my workspace", use_container_width=True):
            save_analysis_run(
                user_id=user_id,
                file_name=st.session_state.get("latest_upload_name", "uploaded_file.csv"),
                scored_df=scored_df,
            )
            st.success("Analysis saved. Scroll down to compare it with your previous uploads.")
    st.markdown("</div>", unsafe_allow_html=True)


def render_history_panel(user_id: int) -> None:
    history = list_analysis_runs(user_id)
    st.markdown('<div class="panel-card">', unsafe_allow_html=True)
    st.subheader("My Fraud-Rate Comparisons")
    st.caption("Compare fraud patterns across the files you have uploaded and saved.")

    if history.empty:
        st.info("No saved analysis runs yet. Upload a CSV and click 'Save this analysis to my workspace'.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    summary_cols = st.columns(3)
    summary_cols[0].metric("Saved runs", f"{len(history)}")
    summary_cols[1].metric("Latest predicted fraud rate", f"{history.iloc[0]['predicted_fraud_rate']:.2f}%")
    summary_cols[2].metric("Latest file", str(history.iloc[0]['file_name']))

    chart_frame = history.sort_values("uploaded_at").set_index("uploaded_at")
    st.line_chart(chart_frame[["predicted_fraud_rate"]], height=220)
    if history["actual_fraud_rate"].notna().any():
        compare_frame = chart_frame[["predicted_fraud_rate", "actual_fraud_rate"]].dropna(how="all")
        st.line_chart(compare_frame, height=220)

    display_history = history.copy()
    display_history["uploaded_at"] = display_history["uploaded_at"].dt.strftime("%Y-%m-%d %H:%M")
    st.dataframe(display_history, use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)


def main() -> None:
    initialize_app()
    st.markdown(APP_CSS, unsafe_allow_html=True)

    if st.session_state["user"] is None:
        render_auth_screen()
        return

    if not Path(DEFAULT_MODEL_PATH).exists():
        st.error(
            f"Model artifact missing at {DEFAULT_MODEL_PATH}. Run `.\\venv\\Scripts\\python.exe train_model.py` first."
        )
        st.stop()

    artifact = get_artifact(DEFAULT_MODEL_PATH)
    feature_frame, target = get_dataset_bundle(DEFAULT_DATA_PATH)
    initialize_transaction_state(feature_frame)
    render_sidebar_controls(feature_frame, target)
    render_user_sidebar()

    summary = artifact_summary(artifact)
    render_hero(summary)

    transaction = render_feature_editor(feature_frame)
    st.session_state["transaction"] = transaction
    result = score_transaction(transaction, artifact)
    probability = result["probability"]
    threshold = result["threshold"]
    label = result["label"]

    card1, card2, card3 = st.columns(3)
    with card1:
        render_metric_card("Fraud probability", f"{probability:.4f}", "The model's estimated likelihood that this transaction is fraudulent.")
    with card2:
        render_metric_card("Decision threshold", f"{threshold:.4f}", "The tuned cutoff chosen to balance precision and recall.")
    with card3:
        render_metric_card("Predicted class", label, "Final class label after comparing the score against the threshold.")

    main_left, main_right = st.columns([1.05, 0.95])
    with main_left:
        render_status_panel(probability, threshold)
        st.progress(min(max(probability, 0.0), 1.0), text="Fraud risk gauge")
        render_contribution_tables(result)
    with main_right:
        render_model_snapshot(summary)

    st.markdown("")
    render_batch_scoring_panel(feature_frame, artifact, user_id=st.session_state["user"]["id"])
    st.markdown("")
    render_history_panel(user_id=st.session_state["user"]["id"])


if __name__ == "__main__":
    main()
