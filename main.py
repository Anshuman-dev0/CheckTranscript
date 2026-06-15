import streamlit as st
import pandas as pd
import json
import os
import re
import concurrent.futures
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# App configuration
st.set_page_config(
    page_title="AgentQ Compliance Analyzer",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium CSS styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    /* Main Background & Cards */
    .stApp {
        background-color: #131411;
        color: #e6e5d3;
    }
    
    .compliance-card {
        background: rgba(29, 31, 26, 0.5);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(230, 229, 211, 0.08);
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 20px;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
    }
    
    /* Headers */
    .main-title {
        font-size: 3rem;
        font-weight: 800;
        background: linear-gradient(135deg, #e5ac58 0%, #b9d49f 50%, #e7dbb7 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 5px;
        text-shadow: 0 4px 12px rgba(229, 172, 88, 0.1);
    }
    
    .subtitle {
        color: #a8a798;
        font-size: 1.1rem;
        margin-bottom: 30px;
    }
    
    /* Metric Cards */
    .metric-container {
        display: flex;
        justify-content: space-between;
        gap: 15px;
        margin-bottom: 25px;
    }
    
    .metric-box {
        flex: 1;
        background: linear-gradient(145deg, #1d1f1a 0%, #131411 100%);
        border: 1px solid rgba(230, 229, 211, 0.06);
        border-radius: 12px;
        padding: 22px;
        text-align: center;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.25);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
    }
    
    .metric-box:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(229, 172, 88, 0.1);
        border-color: rgba(229, 172, 88, 0.25);
    }
    
    .metric-label {
        font-size: 0.9rem;
        color: #a8a798;
        text-transform: uppercase;
        letter-spacing: 1.2px;
        margin-bottom: 8px;
        font-weight: 500;
    }
    
    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        color: #e6e5d3;
    }
    
    .metric-value.pass {
        color: #a9c78e;
        text-shadow: 0 0 10px rgba(169, 199, 142, 0.2);
    }
    
    .metric-value.fail {
        color: #e25c5c;
        text-shadow: 0 0 10px rgba(226, 92, 92, 0.2);
    }
    
    .metric-value.info {
        color: #e5ac58;
        text-shadow: 0 0 10px rgba(229, 172, 88, 0.2);
    }
    
    /* Primary Action Buttons */
    .stButton>button[kind="primary"],
    .stFormSubmitButton>button[kind="primary"] {
        background: linear-gradient(135deg, #e5ac58 0%, #cba052 100%) !important;
        color: #131411 !important;
        border: none !important;
        padding: 10px 24px !important;
        font-weight: 600 !important;
        border-radius: 8px !important;
        box-shadow: 0 4px 15px rgba(229, 172, 88, 0.2) !important;
        transition: all 0.3s ease !important;
        width: 100%;
        white-space: nowrap !important;
    }
    
    .stButton>button[kind="primary"]:hover,
    .stFormSubmitButton>button[kind="primary"]:hover {
        background: linear-gradient(135deg, #f5c479 0%, #e5ac58 100%) !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 20px rgba(229, 172, 88, 0.3) !important;
    }
    
    /* Secondary/Danger Buttons (Delete) */
    .stButton>button[kind="secondary"] {
        background: #e25c5c !important;
        color: white !important;
        border: none !important;
        padding: 8px 12px !important;
        font-weight: 500 !important;
        border-radius: 6px !important;
        transition: all 0.2s ease !important;
        width: 100% !important;
        white-space: nowrap !important;
    }
    
    .stButton>button[kind="secondary"]:hover {
        background: #c94a4a !important;
    }
    
    /* Badges */
    .badge-pass {
        background-color: rgba(169, 199, 142, 0.12);
        color: #a9c78e;
        padding: 4px 10px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
        border: 1px solid rgba(169, 199, 142, 0.25);
        display: inline-block;
    }
    
    .badge-fail {
        background-color: rgba(226, 92, 92, 0.12);
        color: #e25c5c;
        padding: 4px 10px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
        border: 1px solid rgba(226, 92, 92, 0.25);
        display: inline-block;
    }
</style>
""", unsafe_allow_html=True)

# Helper function to find best match column names
def detect_columns(columns):
    vpm_col = None
    transcript_col = None
    
    vpm_patterns = [r'\bvpm\b', r'vpm[-_\s]?id', r'\bid\b', r'call[-_\s]?id', r'phone', r'lead[-_\s]?id', r'identifier']
    transcript_patterns = [r'transcript', r'text', r'content', r'utterance', r'dialogue', r'conversation', r'call[-_\s]?text']
    
    # Try finding VPM ID column
    for pattern in vpm_patterns:
        for col in columns:
            if re.search(pattern, col.lower()):
                vpm_col = col
                break
        if vpm_col:
            break
            
    # Try finding transcript column
    for pattern in transcript_patterns:
        for col in columns:
            if re.search(pattern, col.lower()):
                transcript_col = col
                break
        if transcript_col:
            break
            
    # Fallback to first column for VPM and second for transcript if not found
    if not vpm_col and len(columns) > 0:
        vpm_col = columns[0]
    if not transcript_col and len(columns) > 1:
        transcript_col = columns[1]
    elif not transcript_col and len(columns) > 0:
        transcript_col = columns[0]
        
    return vpm_col, transcript_col

# Setup OpenAI client for OpenRouter
def get_openrouter_client(api_key):
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key
    )

# Evaluate a single transcript using LLM
def evaluate_transcript(client, model, transcript, questions, vpm_id):
    questions_list_str = "\n".join([f"- {q}" for q in questions])
    
    prompt = f"""
You are an expert Quality Assurance compliance agent analyzing agent-customer phone call transcripts.
You will be given a transcript and a list of specific questions. Your task is to determine whether the AGENT asked the questions (or semantically equivalent ones) to the customer.

LIST OF QUESTIONS TO CHECK FOR:
{questions_list_str}

TRANSCRIPT:
\"\"\"
{transcript}
\"\"\"

CRITICAL RULES:
1. Verify if the AGENT asked the question.
2. Respond with a JSON object. You must output a JSON object containing a "questions" list.
3. For each question, provide:
   - "question": The exact question text from the list.
   - "asked": boolean (true if the agent asked it/initiated it, false if they missed it).
   - "reason": A brief, one-sentence description explaining why you marked it true/false, referencing the transcript.

OUTPUT JSON FORMAT:
{{
  "questions": [
    {{
      "question": "Question text",
      "asked": true,
      "reason": "The agent asked '...' at the beginning of the call."
    }}
  ]
}}

Provide ONLY the JSON response, with no explanation or backticks.
"""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a professional compliance auditor that responds strictly with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1, # Low temperature for consistency
            response_format={"type": "json_object"}
        )
        
        result_text = response.choices[0].message.content.strip()
        
        if result_text.startswith("```json"):
            result_text = result_text.split("```json")[1].split("```")[0].strip()
        elif result_text.startswith("```"):
            result_text = result_text.split("```")[1].split("```")[0].strip()
            
        data = json.loads(result_text)
        
        if "questions" not in data:
            raise ValueError("Invalid format: 'questions' key missing in LLM output.")
            
        any_missed = False
        missing_questions = []
        detailed_results = {}
        
        for q_res in data["questions"]:
            q_text = q_res.get("question", "")
            asked = q_res.get("asked", False)
            reason = q_res.get("reason", "No reason provided")
            
            detailed_results[q_text] = {
                "asked": asked,
                "reason": reason
            }
            
            if not asked:
                any_missed = True
                missing_questions.append(q_text)
                
        status = "Fail" if any_missed else "Pass"
        
        return {
            "vpm_id": vpm_id,
            "status": status,
            "missing_questions": missing_questions,
            "detailed": detailed_results,
            "raw_response": result_text,
            "error": None
        }
        
    except Exception as e:
        return {
            "vpm_id": vpm_id,
            "status": "Error",
            "missing_questions": [],
            "detailed": {},
            "raw_response": None,
            "error": str(e)
        }

# Main Application Title
st.markdown("<div class='main-title'>AgentQ Compliance Analyzer</div>", unsafe_allow_html=True)
st.markdown("<div class='subtitle'>Automated Call Transcript Quality Assurance via Gemini & OpenRouter</div>", unsafe_allow_html=True)

# ----------------- SIDEBAR -----------------
st.sidebar.markdown("### API Configuration")

# Load OpenRouter key from secrets or environment
api_key = ""
if "OPENROUTER_API_KEY" in st.secrets:
    api_key = st.secrets["OPENROUTER_API_KEY"]
elif os.getenv("OPENROUTER_API_KEY"):
    api_key = os.getenv("OPENROUTER_API_KEY")

# If API key is found, display confirmation but keep the key hidden. Otherwise, show password input.
if api_key:
    st.sidebar.success("API Key configured successfully")
else:
    api_key = st.sidebar.text_input(
        "OpenRouter API Key", 
        type="password", 
        help="API key not found in environment. Please enter it manually."
    )

# Model selection
model_options = [
    "google/gemini-2.5-flash",
    "google/gemini-2.5-pro",
    "meta-llama/llama-3-8b-instruct",
    "mistralai/mistral-7b-instruct",
    "openai/gpt-4o-mini"
]
selected_model = st.sidebar.selectbox("LLM Model", options=model_options, index=0)

# Concurrent settings
concurrency_limit = st.sidebar.slider("Concurrency Limit", min_value=1, max_value=10, value=4, help="Number of concurrent API calls. Higher values run faster but may hit rate limits.")

st.sidebar.markdown("---")
st.sidebar.markdown("### Guidelines")
st.sidebar.markdown("""
1. Upload a CSV or Excel file containing your call records.
2. Define the exact questions the agent is required to ask.
3. The system will inspect each transcript.
4. If any single question is missing, the call is flagged.
5. Download a detailed compliance report with justifications for each call.
""")

# Initialize Session States
if "questions" not in st.session_state:
    st.session_state.questions = [
        "Did the agent verify the customer's city and pincode? (Q1)",
        "Did the agent ask about the property type (independent/apartment), ownership (owner/tenant), and roof rights/NOC? (Q2)",
        "Did the agent verify the terrace material/roof type? (Q3)",
        "Did the agent ask about the rooftop/terrace size? (Q4)",
        "Did the agent ask whether the electricity meter is government or private? (Q5)",
        "Did the agent ask about the monthly electricity bill amount? (Q6)",
        "Did the agent ask about the power cut duration or frequency? (Q7)",
        "Did the agent schedule the home visit date and time slot? (Q8)",
        "Did the agent capture address details and confirm the compiled address? (Q9)"
    ]

if "results" not in st.session_state:
    st.session_state.results = None

if "run_complete" not in st.session_state:
    st.session_state.run_complete = False

# ----------------- MAIN UI -----------------

# Layout Columns
col_left, col_right = st.columns([1, 1])

with col_left:
    st.markdown("<div class='compliance-card'>", unsafe_allow_html=True)
    st.markdown("### Upload Transcripts")
    uploaded_file = st.file_uploader("Upload CSV or Excel file", type=["csv", "xlsx", "xls"])
    st.markdown("</div>", unsafe_allow_html=True)
    
    # Manage Questions
    st.markdown("<div class='compliance-card'>", unsafe_allow_html=True)
    st.markdown("### Compliance Check Questions")
    st.markdown("Define the exact checklist the agent must ask during the call:")
    
    # Render current list
    for idx, question in enumerate(st.session_state.questions):
        q_cols = st.columns([8.5, 1.5])
        q_cols[0].text_input(f"Question {idx+1}", value=question, key=f"q_input_{idx}", disabled=True)
        if q_cols[1].button("Delete", key=f"del_{idx}", type="secondary"):
            st.session_state.questions.pop(idx)
            st.rerun()
            
    # Add new question form
    with st.form("add_question_form", clear_on_submit=True):
        new_q = st.text_input("Add New Compliance Question:")
        submit_new_q = st.form_submit_button("Add Question", type="primary")
        if submit_new_q and new_q.strip():
            st.session_state.questions.append(new_q.strip())
            st.rerun()
            
    st.markdown("</div>", unsafe_allow_html=True)

df = None
vpm_col = None
transcript_col = None

with col_right:
    st.markdown("<div class='compliance-card'>", unsafe_allow_html=True)
    st.markdown("### Column Mapping")
    
    if uploaded_file is not None:
        try:
            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
                
            st.success(f"Successfully loaded file with {len(df)} rows.")
            
            # Detect columns
            detected_vpm, detected_trans = detect_columns(df.columns)
            
            # Dropdowns for column matching
            vpm_col = st.selectbox(
                "Select VPM ID (Call Identifier) Column:",
                options=df.columns,
                index=list(df.columns).index(detected_vpm) if detected_vpm in df.columns else 0
            )
            
            transcript_col = st.selectbox(
                "Select Call Transcript Column:",
                options=df.columns,
                index=list(df.columns).index(detected_trans) if detected_trans in df.columns else 0
            )
            
            # Preview Data
            st.markdown("**Data Preview:**")
            st.dataframe(df[[vpm_col, transcript_col]].head(3), use_container_width=True)
            
        except Exception as e:
            st.error(f"Error reading file: {e}")
    else:
        st.info("Please upload a file to view data and map columns.")
    st.markdown("</div>", unsafe_allow_html=True)

# Run Compliance Check Button
if df is not None and len(st.session_state.questions) > 0:
    st.markdown("---")
    
    if not api_key:
        st.warning("Please configure your OpenRouter API Key in the sidebar to run the analysis.")
    else:
        run_btn = st.button("Run Compliance Verification Pipeline", type="primary")
        
        if run_btn:
            st.session_state.results = []
            st.session_state.run_complete = False
            
            # Prep OpenRouter Client
            client = get_openrouter_client(api_key)
            
            total_records = len(df)
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            st.info(f"Analyzing {total_records} calls using model `{selected_model}`...")
            
            # Threaded execution
            records = []
            for _, row in df.iterrows():
                records.append({
                    "vpm_id": str(row[vpm_col]),
                    "transcript": str(row[transcript_col])
                })
                
            results = [None] * total_records
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency_limit) as executor:
                # Submit jobs
                futures = {
                    executor.submit(
                        evaluate_transcript,
                        client,
                        selected_model,
                        rec["transcript"],
                        st.session_state.questions,
                        rec["vpm_id"]
                    ): idx
                    for idx, rec in enumerate(records)
                }
                
                completed = 0
                for future in concurrent.futures.as_completed(futures):
                    idx = futures[future]
                    try:
                        res = future.result()
                        results[idx] = res
                    except Exception as exc:
                        results[idx] = {
                            "vpm_id": records[idx]["vpm_id"],
                            "status": "Error",
                            "missing_questions": [],
                            "detailed": {},
                            "raw_response": None,
                            "error": str(exc)
                        }
                    
                    completed += 1
                    # Update progress
                    progress_val = completed / total_records
                    progress_bar.progress(progress_val)
                    status_text.text(f"Processed {completed} of {total_records} calls ({int(progress_val*100)}% complete)...")
                    
            st.session_state.results = results
            st.session_state.run_complete = True
            st.success("Compliance analysis execution complete!")
            st.rerun()

# ----------------- RESULTS DASHBOARD -----------------
if st.session_state.run_complete and st.session_state.results:
    results_df = pd.DataFrame(st.session_state.results)
    
    # Calculate statistics
    total_calls = len(results_df)
    passed_calls = len(results_df[results_df["status"] == "Pass"])
    failed_calls = len(results_df[results_df["status"] == "Fail"])
    error_calls = len(results_df[results_df["status"] == "Error"])
    
    compliance_rate = (passed_calls / total_calls) * 100 if total_calls > 0 else 0
    
    # KPI Grid
    st.markdown("### Compliance Summary Dashboard")
    st.markdown(f"""
    <div class="metric-container">
        <div class="metric-box">
            <div class="metric-label">Total Calls Evaluated</div>
            <div class="metric-value info">{total_calls}</div>
        </div>
        <div class="metric-box">
            <div class="metric-label">Compliance Rate</div>
            <div class="metric-value pass">{compliance_rate:.1f}%</div>
        </div>
        <div class="metric-box">
            <div class="metric-label">Passed Calls</div>
            <div class="metric-value pass">{passed_calls}</div>
        </div>
        <div class="metric-box">
            <div class="metric-label">Failed Calls (Missing Qs)</div>
            <div class="metric-value fail">{failed_calls}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    if error_calls > 0:
        st.warning(f"{error_calls} calls encountered processing errors. Check the table below for details.")
        
    # Create clean dataframes for presentation
    presentation_rows = []
    for r in st.session_state.results:
        presentation_rows.append({
            "VPM ID": r["vpm_id"],
            "Status": r["status"],
            "Missing Questions": ", ".join(r["missing_questions"]) if r["missing_questions"] else "None",
            "Errors": r["error"] if r["error"] else "None"
        })
    pres_df = pd.DataFrame(presentation_rows)
    
    # Layout tabs for results
    tab_overview, tab_failed, tab_detail = st.tabs(["Overview Report", "Failed VPM IDs Only", "In-Depth Call Inspector"])
    
    with tab_overview:
        st.markdown("#### Complete Compliance Report")
        st.dataframe(pres_df, use_container_width=True)
        
        # Prepare full CSV for export
        # Build comprehensive dataframe with answers and reasons for each question
        export_rows = []
        for idx, row in df.iterrows():
            vpm_val = str(row[vpm_col])
            res_item = next((r for r in st.session_state.results if r["vpm_id"] == vpm_val), None)
            
            item_dict = {
                "VPM ID": vpm_val,
                "Transcript": str(row[transcript_col]),
                "Status": res_item["status"] if res_item else "Unknown",
                "Missing Questions": ", ".join(res_item["missing_questions"]) if res_item and res_item["missing_questions"] else "None",
            }
            
            # Add details for each question checked
            for q in st.session_state.questions:
                if res_item and q in res_item.get("detailed", {}):
                    item_dict[f"Q: {q} (Asked?)"] = "Yes" if res_item["detailed"][q]["asked"] else "No"
                    item_dict[f"Q: {q} (Reason)"] = res_item["detailed"][q]["reason"]
                else:
                    item_dict[f"Q: {q} (Asked?)"] = "N/A"
                    item_dict[f"Q: {q} (Reason)"] = "N/A"
                    
            export_rows.append(item_dict)
            
        full_export_df = pd.DataFrame(export_rows)
        csv_data = full_export_df.to_csv(index=False).encode('utf-8')
        
        st.download_button(
            label="Download Full Audit Report (CSV)",
            data=csv_data,
            file_name="agent_compliance_full_report.csv",
            mime="text/csv",
        )
        
    with tab_failed:
        st.markdown("#### VPM IDs with Missing Questions (Non-Compliant)")
        failed_only_df = pres_df[pres_df["Status"] == "Fail"]
        
        if len(failed_only_df) > 0:
            st.dataframe(failed_only_df[["VPM ID", "Missing Questions"]], use_container_width=True)
            
            # Simple list of failed VPM IDs for easy copying
            failed_vpm_ids = failed_only_df["VPM ID"].tolist()
            st.code("\n".join(failed_vpm_ids), language="text")
            
            # Download failed list only
            failed_csv = pd.DataFrame({"VPM ID": failed_vpm_ids}).to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Download Non-Compliant VPM IDs (CSV)",
                data=failed_csv,
                file_name="non_compliant_vpm_ids.csv",
                mime="text/csv",
            )
        else:
            st.balloons()
            st.success("Spectacular! All calls are fully compliant. No missing questions!")
            
    with tab_detail:
        st.markdown("#### Select a Call to Audit Details")
        selected_vpm = st.selectbox("Select VPM ID:", options=[r["vpm_id"] for r in st.session_state.results])
        
        if selected_vpm:
            # Find the original row and response
            orig_row = df[df[vpm_col].astype(str) == selected_vpm].iloc[0]
            res_item = next((r for r in st.session_state.results if r["vpm_id"] == selected_vpm), None)
            
            if res_item:
                detail_col1, detail_col2 = st.columns([1, 1])
                
                with detail_col1:
                    status_badge = "<span class='badge-pass'>Pass</span>" if res_item["status"] == "Pass" else "<span class='badge-fail'>Fail</span>"
                    st.markdown(f"**Call ID:** `{selected_vpm}` | **Compliance Status:** {status_badge}", unsafe_allow_html=True)
                    st.markdown("##### Call Transcript")
                    st.info(orig_row[transcript_col])
                    
                with detail_col2:
                    st.markdown("##### Compliance Checklist Verification")
                    
                    for q in st.session_state.questions:
                        q_detail = res_item.get("detailed", {}).get(q, None)
                        if q_detail:
                            is_asked = q_detail["asked"]
                            icon = "[Yes]" if is_asked else "[No]"
                            color = "#a9c78e" if is_asked else "#e25c5c"
                            
                            st.markdown(f"""
                            <div style="padding: 10px; margin-bottom: 10px; border-left: 4px solid {color}; background-color: rgba(29, 31, 26, 0.5); border-radius: 0 8px 8px 0;">
                                <strong>{icon} {q}</strong><br/>
                                <span style="font-size: 0.9rem; color: #cbd5e1;">{q_detail['reason']}</span>
                            </div>
                            """, unsafe_allow_html=True)
                        else:
                            st.markdown(f"**{q}** (Not Evaluated/Error)")
            else:
                st.error("Could not find audit details for selected VPM ID.")
