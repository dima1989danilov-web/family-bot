import streamlit as st
from openai import OpenAI
import requests
import uuid
import urllib3
import httpx
from sqlalchemy import create_engine, text
import pandas as pd

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(page_title="Семейный помощник", layout="centered", page_icon="🤖")
st.title("🤖 Семейный помощник")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112.")

# --- Подключение к базе данных ---
@st.cache_resource
def get_db_engine():
    return create_engine(st.secrets["DATABASE_URL"])

try:
    engine = get_db_engine()
except Exception as e:
    st.error(f"Ошибка в ссылке DATABASE_URL: {e}")
    st.stop()

# --- Управление ID пользователя (через URL, чтобы история не терялась) ---
if "user_id" not in st.session_state:
    if "uid" in st.query_params:
        st.session_state.user_id = st.query_params["uid"]
    else:
        new_id = str(uuid.uuid4())
        st.query_params["uid"] = new_id
        st.session_state.user_id = new_id

user_id = st.session_state.user_id

# --- GigaChat ---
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
        token_response = requests.post(auth_url, headers=headers, data=payload, verify=False)
        access_token = token_response.json()['access_token']
        http_client = httpx.Client(verify=False)
        return OpenAI(api_key=access_token, base_url="https://api.giga.chat/v1", http_client=http_client)
    except Exception as e:
        st.error(f"Ошибка GigaChat: {e}")
        st.stop()

client = get_gigachat_client()

# === БОКОВАЯ ПАНЕЛЬ ===
with st.sidebar:
    st.header("👤 Профиль")
    user_name = st.text_input("Как к вам обращаться?", "Друг")
    user_gender = st.selectbox("Ваш пол:", ["Мужчина", "Женщина"])
    user_age = st.slider("Ваш возраст:", 14, 90, 30)
    user_role = st.selectbox("Ваша роль:", ["Муж", "Жена", "Партнер", "Партнерша", "Родитель"])
    
    st.divider()
    
    # Кнопка проверки базы данных
    if st.button("Тест базы данных"):
        try:
            with engine.connect() as conn:
                res = conn.execute(text("SELECT COUNT(*) FROM messages")).fetchone()
                st.success(f"Связь есть! Сообщений в базе: {res[0]}")
        except Exception as e:
            st.error(f"База не отвечает: {e}")

    if st.button("🗑️ Очистить чат", use_container_width=True):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM messages WHERE user_id = :uid"), {"uid": user_id})
        st.session_state.messages = []
        st.rerun()

# === ЗАГРУЗКА ИСТОРИИ ===
def load_messages(uid):
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT role, content FROM messages WHERE user_id = :uid ORDER BY created_at ASC"), {"uid": uid})
            return [{"role": row[0], "content": row[1]} for row in result]
    except Exception:
        return []

if "messages" not in st.session_state:
    st.session_state.messages = load_messages(user_id)
    if not st.session_state.messages:
        welcome = f"Здравствуйте, {user_name}! С чего начнем?"
        st.session_state.messages = [{"role": "assistant", "content": welcome}]
        try:
            with engine.begin() as conn:
                conn.execute(text("INSERT INTO messages (user_id, role, content) VALUES (:uid, :role, :content)"), 
                             {"uid": user_id, "role": "assistant", "content": welcome})
        except Exception:
            pass

def save_message(uid, role, content):
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO messages (user_id, role, content) VALUES (:uid, :role, :content)"), 
                         {"uid": uid, "role": role, "content": content})
    except Exception as e:
        st.error(f"Ошибка записи в базу: {e}")

# === ЧАТ ===
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Опишите ситуацию..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    save_message(user_id, "user", prompt)
    
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):
            system_prompt = f"Ты — семейный психолог. Клиент: {user_name} ({user_gender}, {user_age} лет, {user_role})."
            try:
                response = client.chat.completions.create(
                    model="GigaChat-2", 
                    messages=[{"role": "system", "content": system_prompt}] + st.session_state.messages,
                )
                answer = response.choices[0].message.content
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
                save_message(user_id, "assistant", answer)
            except Exception as e:
                st.error(f"Ошибка: {e}")
