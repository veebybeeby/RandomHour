import streamlit as st
import pandas as pd
import random
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
from io import StringIO

# --- Load Google Service Account credentials from Streamlit secrets ---
try:
    creds_json_str = st.secrets["google_service_account"]["key"]
    creds_dict = json.load(StringIO(creds_json_str))
except KeyError:
    st.error("Google service account secret not found. Check .streamlit/secrets.toml")
    st.stop()

# --- Authenticate with Google Sheets ---
scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]
creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
client = gspread.authorize(creds)

# --- Connect to the sheet ---
SHEET_NAME = "RandomHour"
SHEET_TAB = 0
sheet = client.open(SHEET_NAME).get_worksheet(SHEET_TAB)

# --- Load all rows once ---
if "prefs" not in st.session_state:
    all_rows = sheet.get_all_values()
    if not all_rows or all_rows[0] != ["User", "Activity"]:
        all_rows = [["User", "Activity"]] + all_rows  # Ensure header

    prefs = {}
    for row in all_rows[1:]:
        if len(row) < 2:
            row += [""]  # pad missing cells
        user, activity = row
        if user not in prefs:
            prefs[user] = {"activities": []}
        if activity.strip():
            prefs[user]["activities"].append(activity)

    st.session_state["prefs"] = prefs
else:
    prefs = st.session_state["prefs"]

# --- Initialize session state for activities ---
if "activities" not in st.session_state:
    st.session_state["activities"] = {}

for user in prefs.keys():
    if user not in st.session_state["activities"]:
        st.session_state["activities"][user] = prefs[user]["activities"][:]
        st.session_state[f"df_{user}"] = pd.DataFrame({"Activity": st.session_state["activities"][user]})

# --- Selected user tracking ---
if "selected_user" not in st.session_state:
    st.session_state["selected_user"] = None

# --- Alphabetical user order ---
user_order = sorted(st.session_state["prefs"].keys())
if st.session_state["selected_user"] not in user_order:
    st.session_state["selected_user"] = user_order[0]

selected_user = st.selectbox(
    "Select User: _(New users can be added at bottom of page)_",
    user_order,
    index=user_order.index(st.session_state["selected_user"])
)
st.session_state["selected_user"] = selected_user

# --- DataFrame for selected user ---
df_key = f"df_{selected_user}"
if df_key not in st.session_state:
    st.session_state[df_key] = pd.DataFrame({"Activity": st.session_state["activities"][selected_user]})

# --- App title ---
st.title("🎲 RandomHour – Activity Picker")

# --- Randomise activity ---
if st.button("🎰 Pick a random activity"):
    activities = st.session_state[df_key]["Activity"].dropna().tolist()
    activities = [a for a in activities if a.strip()]
    if activities:
        chosen = random.choice(activities)
        st.markdown(f"<h2 style='color:#E91E63'>🎉 {chosen} 🎉</h2>", unsafe_allow_html=True)
    else:
        st.info("No activities available. Add some first!")

st.markdown("<br>", unsafe_allow_html=True)

# --- Instructions + Save button ---
col1, col2 = st.columns([7, 1])
with col1:
    st.markdown("""
        <div style="display: flex; align-items: flex-end; height: 35px;">
            <span style="font-style: italic; font-size: 14px;">
                Edit your activity list in the table below and press Save when ready.
            </span>
        </div>
    """, unsafe_allow_html=True)
with col2:
    save_pressed = st.button("💾 Save", key=f"save_{selected_user}")
    st.markdown("""
        <style>
        div.stButton > button {
            background-color: #E91E63;
            color: white;
            font-size: 12px;
            padding: 4px 10px;
            border-radius: 5px;
            width: 100%;
        }
        div.stButton > button:hover {
            background-color: #d81b60;
            color: white;
        }
        </style>
    """, unsafe_allow_html=True)

# --- Editable table ---
widget_key = f"widget_{selected_user}"
edited_df = st.data_editor(
    st.session_state[df_key],
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    key=widget_key,
    height=913
)

# --- Save logic ---
if save_pressed:
    activities = edited_df["Activity"].dropna().tolist()
    st.session_state["activities"][selected_user] = activities
    st.session_state["prefs"][selected_user]["activities"] = activities
    st.session_state[df_key] = edited_df

    # --- Update Google Sheet ---
    header = ["User", "Activity"]
    all_rows = []
    for user, data in st.session_state["prefs"].items():
        for act in data["activities"]:
            if act.strip():
                all_rows.append([str(user), str(act)])

    # Always write header + rows
    sheet.update("A1", [header] + all_rows)

    st.toast("Activities saved", icon="✅")
