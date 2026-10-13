import os
import requests
import streamlit as st

st.set_page_config(page_title='AI Medical Assistant', page_icon='🩺', layout='centered')
API_URL = st.secrets.get('API_URL', os.getenv('API_URL', 'http://localhost:8000')).rstrip('/')
st.title('🩺 AI Medical Assistant')
st.warning('Educational information only, not medical advice. If you have emergency symptoms, seek immediate medical care.')

def api(method, path, **kwargs):
    response = requests.request(method, f'{API_URL}{path}', timeout=120, **kwargs)
    response.raise_for_status()
    return response.json() if response.content else None

if 'conversation_id' not in st.session_state:
    st.session_state.conversation_id = None
if 'messages' not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header('Conversations')
    if st.button('➕ New chat', use_container_width=True):
        st.session_state.conversation_id = None
        st.session_state.messages = []
        st.rerun()
    try:
        conversations = api('GET', '/conversations')
        for conversation in conversations:
            if st.button(conversation['title'], key=conversation['id'], use_container_width=True):
                st.session_state.conversation_id = conversation['id']
                st.session_state.messages = api('GET', f"/conversations/{conversation['id']}/messages")
                st.rerun()
    except requests.RequestException:
        st.error('Backend unavailable. Start FastAPI and check API_URL.')
    if st.session_state.conversation_id and st.button('🗑 Delete current chat', use_container_width=True):
        try:
            api('DELETE', f"/conversations/{st.session_state.conversation_id}")
            st.session_state.conversation_id = None
            st.session_state.messages = []
            st.rerun()
        except requests.RequestException:
            st.error('Could not delete chat.')

for message in st.session_state.messages:
    with st.chat_message(message['role']):
        st.markdown(message['content'])

if prompt := st.chat_input('Describe your symptoms or answer a follow-up question...'):
    st.session_state.messages.append({'role': 'user', 'content': prompt})
    with st.chat_message('user'):
        st.markdown(prompt)
    with st.chat_message('assistant'):
        with st.spinner('Thinking...'):
            try:
                result = api('POST', '/chat', json={'conversation_id': st.session_state.conversation_id, 'message': prompt})
                st.session_state.conversation_id = result['conversation_id']
                reply = result['reply']
                st.markdown(reply)
                st.session_state.messages.append({'role': 'assistant', 'content': reply})
            except requests.RequestException:
                st.error('Could not reach the backend or AI service. Please try again.')
                st.session_state.messages.pop()
    st.rerun()
