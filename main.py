import streamlit as st
from openai import OpenAI
import requests
import uuid
import urllib3
import httpx
from sqlalchemy import create_engine, text
import time

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(page_title="Семейный помощник", layout="centered", page_icon="🌿")

# --- База данных ---
@st.cache_resource
def get_db_engine():
    return create_engine(st.secrets["DATABASE_URL"])

engine = get_db_engine()

# --- Подключение к GigaChat ---
@st.cache_resource(ttl=1500, show_spinner=False)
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

# ==========================================
# ЭКРАН ВХОДА
# ==========================================
if "room" not in st.query_params:
    st.title("💑 Добро пожаловать в Семейный помощник")
    st.write("Это безопасное пространство для пар. Здесь вы можете обсудить свои отношения с ИИ-медиатором.")
    
    tab1, tab2 = st.tabs(["Создать новую комнату", "Войти по коду"])
    
    with tab1:
        if st.button("➕ Создать комнату", use_container_width=True, type="primary"):
            new_room = str(uuid.uuid4())[:6].upper()
            st.query_params["room"] = new_room
            st.rerun()
            
    with tab2:
        room_input = st.text_input("Введите код комнаты:").upper().strip()
        if st.button("Войти", use_container_width=True):
            if room_input:
                st.query_params["room"] = room_input
                st.rerun()
            else:
                st.error("Пожалуйста, введите код.")
    st.stop()

# ==========================================
# ВНУТРИ КОМНАТЫ
# ==========================================
room_id = st.query_params["room"]

st.title(f"💑 Комната: {room_id}")
st.info("💡 Чтобы пригласить партнера, просто скопируйте ссылку из адресной строки браузера и отправьте ему.")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112.")

def load_profile(rid):
    try:
        with engine.connect() as conn:
            res = conn.execute(text("SELECT * FROM profiles WHERE room_id = :rid"), {"rid": rid}).fetchone()
            return res
    except:
        return None

profile_data = load_profile(room_id)

u1_name_def = profile_data[1] if profile_data else "Партнер 1"
u2_name_def = profile_data[5] if profile_data else "Партнер 2"

# === БОКОВАЯ ПАНЕЛЬ ===
with st.sidebar:
    st.header("👤 Кто вы сейчас?")
    current_speaker = st.radio(
        "Выберите себя:", 
        [u1_name_def, u2_name_def],
        help="Это нужно, чтобы ИИ знал, кто именно пишет сообщение."
    )
    
    st.divider()
    
    with st.expander("📋 Настройки карточек пары"):
        with st.form("profile_form"):
            st.subheader("Партнер 1")
            u1_name = st.text_input("Имя 1", u1_name_def)
            u1_age = st.slider("Возраст 1", 14, 90, profile_data[2] if profile_data else 30)
            u1_gender = st.selectbox("Пол 1", ["Мужчина", "Женщина"], index=0 if profile_data and profile_data[3]=="Мужчина" else 1)
            u1_role = st.text_input("Роль 1", profile_data[4] if profile_data else "Муж")
            
            st.subheader("Партнер 2")
            u2_name = st.text_input("Имя 2", u2_name_def)
            u2_age = st.slider("Возраст 2", 14, 90, profile_data[6] if profile_data else 30)
            u2_gender = st.selectbox("Пол 2", ["Мужчина", "Женщина"], index=0 if profile_data and profile_data[7]=="Мужчина" else 1)
            u2_role = st.text_input("Роль 2", profile_data[8] if profile_data else "Жена")
            u2_traits = st.text_area("Особенности характера 2", profile_data[9] if profile_data else "")

            if st.form_submit_button("💾 Сохранить карточки"):
                try:
                    with engine.begin() as conn:
                        conn.execute(text("DELETE FROM profiles WHERE room_id = :rid"), {"rid": room_id})
                        conn.execute(text("""
                            INSERT INTO profiles (room_id, user1_name, user1_age, user1_gender, user1_role, user2_name, user2_age, user2_gender, user2_role, user2_traits) 
                            VALUES (:rid, :u1n, :u1a, :u1g, :u1r, :u2n, :u2a, :u2g, :u2r, :u2t)
                        """), {
                            "rid": room_id, "u1n": u1_name, "u1a": u1_age, "u1g": u1_gender, "u1r": u1_role,
                            "u2n": u2_name, "u2a": u2_age, "u2g": u2_gender, "u2r": u2_role, "u2t": u2_traits
                        })
                    st.success("Сохранено!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Ошибка: {e}")

    st.divider()

    # Кнопка очистки истории
    if st.button("🗑️ Очистить историю комнаты", use_container_width=True, type="secondary"):
        try:
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM messages WHERE room_id = :rid"), {"rid": room_id})
            st.success("История чата очищена!")
            st.rerun()
        except Exception as e:
            st.error(f"Ошибка очистки: {e}")
        
    if st.button("🚪 Выйти из комнаты", use_container_width=True):
        st.query_params.clear()
        st.rerun()

# --- Функции работы с сообщениями ---
def load_messages(rid):
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT sender_name, content FROM messages WHERE room_id = :rid ORDER BY created_at ASC"), {"rid": rid})
            return [{"sender": row[0], "content": row[1]} for row in result]
    except:
        return []

def save_message(rid, sender, content):
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO messages (room_id, sender_name, content) VALUES (:rid, :sender, :content)"), 
                         {"rid": rid, "sender": sender, "content": content})
    except:
        pass

# --- ОТОБРАЖЕНИЕ ЧАТА С АВТООБНОВЛЕНИЕМ ---
# Мы обернули функцию в @st.fragment(run_every="3s"), чтобы она обновлялась сама каждые 3 секунды
@st.fragment(run_every="3s")
def render_chat():
    messages = load_messages(room_id)
    
    if not messages:
        welcome = "Здравствуйте! Я ваш семейный медиатор. Заполните карточки в меню слева и напишите, что вас беспокоит."
        save_message(room_id, "Психолог", welcome)
        # Используем run_scope="fragment", чтобы не перезагружать всю страницу, а только этот блок
        st.rerun(scope="fragment")

    for msg in messages:
        if msg["sender"] == "Психолог":
            with st.chat_message("assistant", avatar="👩‍⚕️"):
                st.markdown(msg["content"])
        else:
            with st.chat_message("user", avatar="👤"):
                st.caption(f"**{msg['sender']}**")
                st.markdown(msg["content"])

# Вызываем функцию отображения
render_chat()

# --- Ввод сообщения ---
if prompt := st.chat_input(f"Сообщение от {current_speaker}..."):
    save_message(room_id, current_speaker, prompt)
    
    # Загружаем актуальную историю
    messages = load_messages(room_id)
    
    history_for_ai = []
    for msg in messages[-10:]:
        if msg["sender"] == "Психолог":
            history_for_ai.append({"role": "assistant", "content": msg["content"]})
        else:
            history_for_ai.append({"role": "user", "content": f"Пользователь {msg['sender']} сказал: {msg['content']}"})
            
    history_for_ai.append({"role": "user", "content": f"Пользователь {current_speaker} только что написал: {prompt}"})

    with st.spinner("Медиатор анализирует..."):
        system_prompt = f"""
        Ты — профессиональный семейный психолог-медиатор. 
        Сейчас в чате общаются двое: {u1_name_def} и {u2_name_def}.
        
        ТВОИ СТРОГИЕ ПРАВИЛА:
        1. Ты пишешь ТОЛЬКО от лица Психолога. Не имитируй ответы партнеров!
        2. Ты работаешь с парой. Когда пишет один из партнеров (например, {current_speaker}), твоя задача — ответить ему, но ОБЯЗАТЕЛЬНО вовлечь в диалог второго партнера.
        3. Используй технику медиации: "Я слышу тебя, {current_speaker}. А что ты, {u2_name_def if current_speaker == u1_name_def else u1_name_def}, думаешь по этому поводу?" или "Поделись, как это отзывается у тебя?"
        4. Твоя цель — помочь им услышать друг друга. Не принимай ничью сторону.
        """
        
        try:
            response = client.chat.completions.create(
                model="GigaChat-2", 
                messages=[{"role": "system", "content": system_prompt}] + history_for_ai,
            )
            answer = response.choices[0].message.content
            save_message(room_id, "Психолог", answer)
            st.rerun() # Перезапускаем страницу, чтобы сразу увидеть ответ
        except Exception as e:
            st.error(f"Ошибка: {e}")
