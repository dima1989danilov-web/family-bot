import streamlit as st
from openai import OpenAI
import requests
import uuid
import urllib3
import httpx

# Отключаем предупреждения о сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(page_title="Семейный помощник", layout="centered")
st.title("🤖 Семейный помощник")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112 или психологам (8-800-2000-122).")

@st.cache_resource(show_spinner=False)
def get_gigachat_client():
    try:
        auth_key = st.secrets["GIGACHAT_AUTH_KEY"]
        auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
        
        payload = 'scope=GIGACHAT_API_PERS'
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json',
            'RqUID': str(uuid.uuid4()),
            'Authorization': f'Basic {auth_key}'
        }
        
        # Запрашиваем токен (verify=False нужен для Сбера)
        token_response = requests.post(auth_url, headers=headers, data=payload, verify=False)
        access_token = token_response.json()['access_token']

        # Создаем HTTP-клиент, который не проверяет SSL-сертификаты
        http_client = httpx.Client(verify=False)

        # Возвращаем клиент с правильным адресом и отключенной проверкой
        return OpenAI(
            api_key=access_token,
            base_url="https://api.giga.chat/v1", 
            http_client=http_client 
        )
    except Exception as e:
        st.error(f"Ошибка авторизации: Проверьте ключ GIGACHAT_AUTH_KEY. Текст ошибки: {e}")
        st.stop()

client = get_gigachat_client()

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Здравствуйте! Я ваш помощник по семейным отношениям. С чем бы вы хотели поработать сегодня?"}]

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Задайте ваш вопрос..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):
            system_prompt = "Ты — дружелюбный и эмпатичный помощник по семейным отношениям. Не ставь диагнозы, предлагай бережные советы и задавай наводящие вопросы. Если пользователь говорит о насилии или суициде, сразу выдавай номер 112."
            
            try:
                response = client.chat.completions.create(
                    model="GigaChat-2", 
                    messages=[{"role": "system", "content": system_prompt}] + st.session_state.messages,
                )
                answer = response.choices[0].message.content
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
            except Exception as e:
                st.error(f"Произошла ошибка при обращении к GigaChat: {e}")
                st.error(f"Произошла ошибка при обращении к GigaChat: {e}")
