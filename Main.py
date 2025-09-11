import streamlit as st
import pandas as pd
import random
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
from io import StringIO

# --- Load Google service account from Streamlit secrets ---
creds_json = st.secrets["google_service_account"]["key"]
creds_dict = json.load(StringIO(creds_json))
creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
])

# --- Connect to Google Sheets ---
client = gspread.authorize(creds)
SHEET_NAME = "RandomHour"
SHEET_TAB = 0  # first tab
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

# --- Initialize activities session state ---
if "activities" not in st.session_state:
    st.session_state["activities"] = {}

for user in prefs.keys():
    if user not in st.session_state["activities"]:
        st.session_state["activities"][user] = prefs[user]["activities"][:]
        st.session_state[f"df_{user}"] = pd.DataFrame({"Activity": st.session_state["activities"][user]})

# --- Build user order ---
user_order = sorted(st.session_state["prefs"].keys())

# --- Get user from URL query params ---
param_user = st.query_params.get("user")
if param_user:
    param_user = param_user[0]  # first value
if param_user not in user_order:
    param_user = None

# --- Set session_state only if missing or invalid ---
if "selected_user" not in st.session_state or st.session_state["selected_user"] not in user_order:
    st.session_state["selected_user"] = param_user or (user_order[0] if user_order else None)

# --- User selectbox ---
selected_user = st.selectbox(
    "Select User: _(New users can be added at bottom of page)_",
    user_order,
    index=user_order.index(st.session_state["selected_user"])
)
st.session_state["selected_user"] = selected_user

# --- Update URL query params to match selection ---
st.query_params = {"user": selected_user}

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
                Edit your activity list in the table below and press Save.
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

    sheet.resize(rows=1)
    sheet.update("A1", [header] + all_rows if all_rows else [header])

    st.toast("Activities saved", icon="✅")

# --- Add new user at the bottom ---
st.markdown("<hr>", unsafe_allow_html=True)
st.subheader("Add a new user")
new_user = st.text_input("User name:", key="new_user_input_bottom")
add_pressed = st.button("Add User", key="add_user_bottom")

if add_pressed:
    new_user = new_user.strip()
    if not new_user:
        st.warning("Please enter a valid name.")
    elif new_user in st.session_state["prefs"]:
        st.warning(f"User '{new_user}' already exists.")
    else:
        default_activity = "Watch TV"
        st.session_state["prefs"][new_user] = {"activities": [default_activity]}
        st.session_state["activities"][new_user] = [default_activity]
        st.session_state[f"df_{new_user}"] = pd.DataFrame({"Activity": [default_activity]})

        # Update Google Sheet
        all_rows = []
        for user, data in st.session_state["prefs"].items():
            for act in data["activities"]:
                if act.strip():
                    all_rows.append([str(user), str(act)])
        sheet.resize(rows=1)
        sheet.update("A1", [header] + all_rows if all_rows else [header])

        # Select the new user and update URL
        st.session_state["selected_user"] = new_user
        st.query_params = {"user": new_user}
        st.rerun()
