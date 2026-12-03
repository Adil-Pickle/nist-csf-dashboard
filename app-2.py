import streamlit as st
import pandas as pd

# ---------------------------------------------------------
# Page configuration
# ---------------------------------------------------------
st.set_page_config(
    page_title="NIST CSF 2.0 Assessment Tool",
    page_icon="🛡️",
    layout="wide",
)

st.title("🛡️ Student Org NIST CSF 2.0 Risk Dashboard")
st.subheader("Interactive Governance, Risk & Remediation Simulator")

# ---------------------------------------------------------
# Load and normalize the Assessment worksheet
# ---------------------------------------------------------
st.sidebar.header("📂 1. Data Source")
uploaded_file = st.sidebar.file_uploader(
    "Upload your completed Excel (.xlsx)",
    type=["xlsx"],
)

def load_workbook(file):
    """Read the Assessment worksheet and standardize known column names."""
    df = pd.read_excel(file, sheet_name="Assessment", header=3)
    
    st.write("Columns being read:", df.columns.tolist())
    st.write("First 10 rows:", df.head(10))
    
    df.columns = [str(col).strip() for col in df.columns]

    # Accept the headings used in the course workbook as well as
    # the headings used by the original starter app.py.
    aliases = {
        "Subcategory": "Subcategory Description",
        "Maturity rating (0–3)": "Rating",
        "Maturity rating (0-3)": "Rating",
        "Evidence & justification": "Evidence & Notes",
        "Operational assessment question": "Assessment Question",
    }

    df = df.rename(columns=aliases)
    # Keep only rows with valid NIST subcategory IDs.
    df["Subcategory ID"] = df["Subcategory ID"].astype("string").str.strip()

    df = df[
            df["Subcategory ID"].str.match(
            r"^[A-Z]{2}\.[A-Z]{2}-\d{2}$",
            na=False
        )
    ].copy()

    st.write("Rows remaining after filtering:", len(df))
    st.write("Subcategory IDs:", df["Subcategory ID"].tolist())

    required_columns = [
        "Function",
        "Subcategory ID",
        "Rating",
        "Evidence & Notes",
    ]
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(
            "The Assessment worksheet is missing these required columns: "
            + ", ".join(missing)
            + ". Found columns: "
            + ", ".join(df.columns)
        )

    # Provide a description column if the workbook uses a different layout.
    if "Subcategory Description" not in df.columns:
        df["Subcategory Description"] = df["Subcategory ID"]

    # Ratings must be numeric whole numbers from 0 through 3.
    original_ratings = df["Rating"].copy()
    df["Rating"] = pd.to_numeric(df["Rating"], errors="coerce")

    if df["Rating"].isna().any():
        bad_rows = df.loc[df["Rating"].isna(), ["Subcategory ID"]].copy()
        bad_rows["Original rating value"] = original_ratings.loc[bad_rows.index]

        st.write("Total rows being read:", len(df))
        st.write("Rows with missing or invalid ratings:", bad_rows)

        raise ValueError(
            "Some values in the Rating column are blank or not numeric. "
            "Enter a rating from 0 to 3 for every control."
        )

    if not df["Rating"].between(0, 3).all():
        raise ValueError("Ratings must be between 0 and 3.")

    df["Rating"] = df["Rating"].astype(int)
    df["Evidence & Notes"] = df["Evidence & Notes"].fillna("").astype(str)
    df["Function"] = df["Function"].fillna("Unassigned").astype(str)
    df["Subcategory ID"] = df["Subcategory ID"].fillna("").astype(str)
    df["Subcategory Description"] = (
        df["Subcategory Description"].fillna("").astype(str)
    )

    return df


try:
    if uploaded_file is not None:
        assessment_df = load_workbook(uploaded_file)
        st.sidebar.success(f"Uploaded: {uploaded_file.name}")
    else:
        assessment_df = load_workbook("nist_assessment.xlsx")
        st.sidebar.success("Loaded nist_assessment.xlsx from the app folder.")

except FileNotFoundError:
    st.warning(
        "Welcome! Upload your completed Excel workbook using the sidebar, "
        "or add nist_assessment.xlsx to the same GitHub repository folder as app.py."
    )
    st.stop()

except Exception as error:
    st.error("The workbook was found, but the app could not read it.")
    st.exception(error)
    st.info(
        "Make sure the workbook contains a worksheet named 'Assessment' "
        "and that each control has a numeric rating from 0 to 3."
    )
    st.stop()

if assessment_df.empty:
    st.error("The Assessment worksheet is empty.")
    st.stop()

# ---------------------------------------------------------
# Interactive Feature 1: Live assessment editor
# ---------------------------------------------------------
st.markdown("---")
st.header("📝 1. Live Assessment Editor")
st.caption(
    "Edit ratings or evidence below. Changes update the dashboard for this session. "
    "Download the edited assessment as an Excel file or CSV when finished."
)

edited_df = st.data_editor(
    assessment_df,
    key="assessment_editor",
    use_container_width=True,
    num_rows="fixed",
    column_config={
        "Rating": st.column_config.NumberColumn(
            "Rating (0–3)",
            min_value=0,
            max_value=3,
            step=1,
            format="%d",
        )
    },
    disabled=[
        col for col in assessment_df.columns
        if col != "Rating" and col != "Evidence & Notes"
    ],
)

# Validate edited values before calculating scores.
edited_df = edited_df.copy()
edited_df["Rating"] = pd.to_numeric(edited_df["Rating"], errors="coerce")
if edited_df["Rating"].isna().any() or not edited_df["Rating"].between(0, 3).all():
    st.error("Every rating must be a whole number from 0 to 3.")
    st.stop()

edited_df["Rating"] = edited_df["Rating"].astype(int)
edited_df["Evidence & Notes"] = edited_df["Evidence & Notes"].fillna("").astype(str)

csv_data = edited_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="📥 Download Edited Assessment (CSV)",
    data=csv_data,
    file_name="updated_nist_assessment.csv",
    mime="text/csv",
)

# ---------------------------------------------------------
# Interactive Feature 2: What-if remediation simulator
# ---------------------------------------------------------
st.sidebar.markdown("---")
st.sidebar.header("🎛️ 2. Remediation Simulator")
st.sidebar.caption(
    "Select controls to simulate improving their maturity rating to Level 3."
)

simulated_df = edited_df.copy()
low_controls = simulated_df[simulated_df["Rating"] < 3]

for idx, row in low_controls.iterrows():
    control_id = row["Subcategory ID"]
    label = f"{control_id} (Current: {row['Rating']})"
    if st.sidebar.checkbox(label, key=f"remediate_{idx}"):
        simulated_df.at[idx, "Rating"] = 3
        simulated_df.at[idx, "Evidence & Notes"] = (
            "[SIMULATED FIX] Control upgraded to Level 3 for demonstration."
        )

st.sidebar.markdown("---")
st.sidebar.header("🔍 3. Filter View")
functions = sorted(simulated_df["Function"].dropna().unique().tolist())
selected_functions = st.sidebar.multiselect(
    "Filter by NIST Function:",
    options=functions,
    default=functions,
)

filtered_df = simulated_df[
    simulated_df["Function"].isin(selected_functions)
].copy()

# ---------------------------------------------------------
# Overall maturity metrics
# ---------------------------------------------------------
original_average = edited_df["Rating"].mean()
simulated_average = simulated_df["Rating"].mean()
average_delta = simulated_average - original_average

original_percent = edited_df["Rating"].sum() / (len(edited_df) * 3) * 100
simulated_percent = simulated_df["Rating"].sum() / (len(simulated_df) * 3) * 100
percent_delta = simulated_percent - original_percent

st.markdown("---")
st.header("📊 Assessment Overview")

col1, col2, col3 = st.columns(3)
col1.metric("Controls Evaluated", len(simulated_df))
col2.metric(
    "Average Maturity Score (0–3)",
    f"{simulated_average:.2f}",
    delta=f"{average_delta:+.2f}" if average_delta else None,
)
col3.metric(
    "Overall Security Posture",
    f"{simulated_percent:.1f}%",
    delta=f"{percent_delta:+.1f}%" if percent_delta else None,
)

# ---------------------------------------------------------
# Visualization and assessment details
# ---------------------------------------------------------
tab1, tab2 = st.tabs(["📈 Function Maturity & Assessment", "🚨 Priority Action Items"])

with tab1:
    st.subheader("Maturity Score by NIST Function")
    if not filtered_df.empty:
        function_scores = (
            filtered_df.groupby("Function", as_index=False)["Rating"]
            .mean()
            .rename(columns={"Rating": "Average Rating"})
        )
        st.bar_chart(
            data=function_scores,
            x="Function",
            y="Average Rating",
        )
    else:
        st.info("Select at least one NIST Function in the sidebar to display the chart.")

    st.subheader("Detailed Control Assessment")

    def highlight_rating(value):
        if value == 0:
            return "background-color: #ff9999; color: black;"
        if value == 1:
            return "background-color: #ffcc99; color: black;"
        if value == 2:
            return "background-color: #ffff99; color: black;"
        if value == 3:
            return "background-color: #99ff99; color: black;"
        return ""

    if not filtered_df.empty:
        st.dataframe(
            filtered_df.style.map(highlight_rating, subset=["Rating"]),
            use_container_width=True,
        )

with tab2:
    st.subheader("Critical & High-Risk Gaps (Rated 0 or 1)")
    critical_gaps = filtered_df[filtered_df["Rating"] <= 1]

    if not critical_gaps.empty:
        for _, row in critical_gaps.iterrows():
            description = row["Subcategory Description"]
            with st.expander(
                f"[{row['Subcategory ID']}] {description} — Rating: {row['Rating']}",
                expanded=True,
            ):
                st.write(f"**Evidence:** {row['Evidence & Notes']}")
    else:
        st.success(
            "No controls rated 0 or 1 in the selected functions. "
            "Every displayed control is rated 2 or higher."
        )

st.caption(
    "Note: Remediation selections are simulations for demonstration purposes. "
    "They do not change the original Excel workbook stored in GitHub."
)
