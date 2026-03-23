import streamlit as st
import requests
from groq import Groq
import os

# ---------------- CONFIG ----------------
BASE_URL = "http://127.0.0.1:8000"

client = Groq(api_key="app key grok")

# ---------------- SESSION ----------------
if "token" not in st.session_state:
    st.session_state.token = None

# ---------------- UI ----------------
st.title("🤖 Agentic AI Dashboard")

# ---------------- AUTH MODE ----------------
if not st.session_state.token:

    option = st.radio("Choose Option", ["Login", "Signup"])

    # -------- SIGNUP --------
    if option == "Signup":
        st.subheader("Create Account")

        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        if st.button("Signup"):
            res = requests.post(
                f"{BASE_URL}/signup",
                json={
                    "email": email,
                    "password": password
                }
            )

            if res.status_code == 200:
                st.success("Account created 🎉 Please login")
            else:
                st.error(res.text)

    # -------- LOGIN --------
    elif option == "Login":
        st.subheader("Login")

        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        if st.button("Login"):
            res = requests.post(
                f"{BASE_URL}/login",
                data={   # ⚠️ OAuth format
                    "username": email,
                    "password": password
                }
            )

            if res.status_code == 200:
                st.session_state.token = res.json()["access_token"]
                st.success("Logged in ✅")
                st.rerun()
            else:
                st.error(res.text)

# ---------------- AFTER LOGIN ----------------
else:
    st.success("Welcome 🚀")

    headers = {
        "Authorization": f"Bearer {st.session_state.token}"
    }
    # -------- CHANGE PASSWORD --------
    st.subheader("🔑 Change Password")

    old_password = st.text_input("Old Password", type="password")
    new_password = st.text_input("New Password", type="password")

    if st.button("Update Password"):
        res = requests.put(
            f"{BASE_URL}/change-password",
            json={
                "old_password": old_password,
                "new_password": new_password
            },
            headers=headers
        )

        if res.status_code == 200:
            st.success("Password updated ✅")
        else:
            st.error(res.text)

    st.divider()

    

    # -------- AI CHAT --------
    st.subheader("💬 Chat with AI Agent")

    user_input = st.text_input("Ask something...")

    def run_agent(user_input):
        response = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": """
You are an AI agent controlling a student system.

IMPORTANT:
Use ONLY these actions:
- create
- read
- update
- delete

Examples:
"add student rahul 21 ai" → {"action": "create", "data": {"name":"rahul","age":21,"course":"ai"}}
"show students" → {"action": "read", "data": {}}
"update student 1 rahul 22 ml" → {"action": "update", "data": {"id":1,"name":"rahul","age":22,"course":"ml"}}
"delete student 1" → {"action": "delete", "data": {"id":1}}

Respond ONLY in JSON:
{"action": "...", "data": {...}}
"""
                },
                {"role": "user", "content": user_input}
            ],
            model="llama-3.1-8b-instant"
        )

        return response.choices[0].message.content

    if st.button("Run Agent"):
        ai_response = run_agent(user_input)

        st.write("🤖 AI Response:", ai_response)

        try:
            import json

            cleaned = ai_response.strip()
            if "{" in cleaned:
                cleaned = cleaned[cleaned.index("{"): cleaned.rindex("}") + 1]

            action_data = json.loads(cleaned)

            action = action_data.get("action")
            data = action_data.get("data", {})

            # -------- CREATE --------
            if action == "create":
                res = requests.post(
                    f"{BASE_URL}/students",
                    json=data,
                    headers=headers
                )
                st.write(res.json())

            # -------- READ --------
            elif action == "read":
                res = requests.get(
                    f"{BASE_URL}/students",
                    headers=headers
                )
                st.write(res.json())

            # -------- UPDATE --------
            elif action == "update":
                res = requests.put(
                    f"{BASE_URL}/students/{data.get('id')}",
                    json=data,
                    headers=headers
                )
                st.write(res.json())

            # -------- DELETE --------
            elif action == "delete":
                res = requests.delete(
                    f"{BASE_URL}/students/{data.get('id')}",
                    headers=headers
                )
                st.write(res.json())

            else:
                st.warning("Unknown action")

        except Exception as e:
            st.error(f"Parsing error: {e}")
            st.write("Raw:", ai_response)

    # -------- LOGOUT --------
    if st.button("Logout"):
        st.session_state.token = None
        st.rerun()