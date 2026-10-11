import os
import requests
import streamlit as st

st.set_page_config(page_title="Symptom Education", page_icon="🩺")
st.title("🩺 Symptom Education Assistant")
st.info("Educational information only. Not a diagnosis or prescription. For emergencies, seek immediate medical help.")
symptoms = st.text_area("Describe your symptoms", placeholder="e.g., watery eyes and stuffy nose for two days")
if st.button("Get information", type="primary"):
    if len(symptoms.strip()) < 3:
        st.warning("Please enter your symptoms.")
    else:
        with st.spinner("Preparing information..."):
            try:
                base = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
                response = requests.post(f"{base}/assess", json={"symptoms": symptoms}, timeout=90)
                response.raise_for_status()
                data = response.json()
                for title, key in [
                    ("Possible conditions (not a diagnosis)", "possible_conditions"),
                    ("Follow-up questions", "follow_up_questions"),
                    ("General treatment information", "general_treatment_information"),
                    ("Medication safety considerations", "medication_safety_considerations"),
                ]:
                    st.subheader(title)
                    for item in data.get(key, []):
                        st.write("• " + item)
                st.subheader("When to seek care")
                st.write(data.get("when_to_seek_care", ""))
                st.caption(data.get("disclaimer", ""))
            except requests.RequestException:
                st.error("Could not contact the backend. Check that FastAPI is running and the API_URL is correct.")
