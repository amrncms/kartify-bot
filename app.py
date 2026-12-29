import os
import streamlit as st

# على Streamlit Cloud الـkey في Secrets، فنحطه في الـenvironment قبل ما agent_core يتحمّل
if "ANTHROPIC_API_KEY" not in os.environ:
    os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]

from agent_core import run_agent, is_on_topic

REFUSAL = "Sorry, I can only help with Kartify orders."

st.title("Kartify Support")

customer = st.sidebar.selectbox("Logged in as", ["C1", "C2"])
if st.session_state.get("customer_id") != customer:
    st.session_state.customer_id = customer
    st.session_state.history = []   # كل يوزر يبدأ conversation جديدة
    st.session_state.chat = []

if "history" not in st.session_state:
    st.session_state.history = []   # اللي بيروح للـAPI
    st.session_state.chat = []      # اللي بيظهر على الشاشة

for role, text in st.session_state.chat:
    with st.chat_message(role):
        st.write(text)

if question := st.chat_input("Ask about your order"):
    st.session_state.chat.append(("user", question))
    with st.chat_message("user"):
        st.write(question)

    if is_on_topic(question):
        st.session_state.history.append({"role": "user", "content": question})
        answer, _ = run_agent(st.session_state.history, st.session_state.customer_id)
    else:
        answer = REFUSAL

    st.session_state.chat.append(("assistant", answer))
    with st.chat_message("assistant"):
        st.write(answer)