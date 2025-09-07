import streamlit as st
import pandas as pd
import random
import json
from pathlib import Path

# --- File path ---
preferences_file = Path("Preferences.json")  # <- updated file name

# --- Load or initialize preferences ---
if preferences_file.exists():
    try:
        with open(preferences_file, "r") as f:
            prefs = json.load(f)
    except json.JSONDecodeError:
        prefs = {}
else:
    prefs = {}

# --- Default users ---
for user in ["James", "Jess"]:
    if user not in prefs:
        prefs[user] = {"activities": []}

# --- Select user ---
selected_user = st.selectbox("Select User:", list(prefs.keys()))

# --- Initialize session state for activities ---
if "activities" not in st.session_state:
    st.session_state["activities"] = {}

if selected_user not in st.session_state["activities"]:
    st.session_state["activities"][selected_user] = prefs[selected_user].get("activities", [])

# --- Load user's activities into DataFrame ---
df = pd.DataFrame({"Activity": st.session_state["activities"][selected_user]})

st.title("🎲 RandomHour – Activity Picker")
st.markdown("Edit your activities in the table below. Add new rows, remove rows, and pick a random activity!")

# --- Editable table ---
edited_df = st.data_editor(
    df,
    num_rows="dynamic",        # allows adding new rows
    use_container_width=True,
    hide_index=True,
    key=f"editor_{selected_user}"
)

# --- Clean list and update session state & JSON ---
activities = edited_df["Activity"].dropna().tolist()
st.session_state["activities"][selected_user] = activities
prefs[selected_user]["activities"] = activities

with open(preferences_file, "w") as f:
    json.dump(prefs, f, indent=2)

# --- Randomise activity ---
if st.button("🎰 Pick a random activity"):
    if activities:
        chosen = random.choice(activities)
        st.markdown(f"<h2 style='color:#E91E63'>🎉 {chosen} 🎉</h2>", unsafe_allow_html=True)
    else:
        st.info("No activities available. Add some first!")
