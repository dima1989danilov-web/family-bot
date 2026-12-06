import streamlit as st
from openai import OpenAI
import requests
import uuid
import urllib3
import httpx
from sqlalchemy import create_engine, text

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# --- Кастомный дизайн ---
st.markdown("""
    <style>
    html, body, [class*="css"] {
        font-family: 'Helvetica Neue', sans-serif;
    }
    .block-container {
        padding-top: 2rem;
    }
    </style>
    """, unsafe_allow_html=True)

# --- Настройки страницы ---
st.set_page_config(page_title="Семейный помощник", layout="centered", page_icon="🌿")
st.title("🤖 Семейный помощник")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112.")

# --- База данных ---
@st.cache_resource
def get_db_engine():
    return create_engine(st.secrets["DATABASE_URL"])

try:
    engine = get_db_engine()
except Exception as e:
    st.error(f"Ошибка подключения к базе: {e}")
    st.stop()

# --- ID пользователя ---
if "user_id" not in st.session_state:
    if "uid" in st.query_params:
        st.session_state.user_id = st.query_params["uid"]
    else:
        new_id = str(uuid.uuid4())
        st.query_params["uid"] = new_id
        st.session_state.user_id = new_id

user_id = st.session_state.user_id

# --- Подключение к GigaChat ---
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

# --- Фильтр безопасности ---
def check_safety(text):
    dangerous_words = [
        "суицид", "убить", "убийство", "насилие", "бьет", "избивает", 
        "не хочу жить", "повеситься", "изнасилование", "насилует", 
        "резать вены", "покончить с собой", "хочу умереть"
    ]
    text_lower = text.lower()
    for word in dangerous_words:
        if word in text_lower:
            return True
    return False

# --- Загрузка профилей ---
def load_profile(uid):
    try:
        with engine.connect() as conn:
            res = conn.execute(text("SELECT * FROM profiles WHERE user_id = :uid"), {"uid": uid}).fetchone()
            return res
    except:
        return None

profile_data = load_profile(user_id)

# === БОКОВАЯ ПАНЕЛЬ ===
with st.sidebar:
    st.header("📋 Карточки пациентов")
    
    with st.form("profile_form"):
        with st.expander("👤 Карточка 1 (Вы)", expanded=True):
            def_u_name = profile_data[1] if profile_data else "Друг"
            def_u_age = profile_data[2] if profile_data else 30
            def_u_gender = profile_data[3] if profile_data else "Мужчина"
            def_u_role = profile_data[4] if profile_data else "Муж"
            
            u_name = st.text_input("Имя", def_u_name)
            u_age = st.slider("Возраст", 14, 90, def_u_age)
            u_gender = st.selectbox("Пол", ["Мужчина", "Женщина"], index=0 if def_u_gender=="Мужчина" else 1)
            u_role = st.text_input("Роль в семье", def_u_role)

        with st.expander("👥 Карточка 2 (Партнер)", expanded=True):
            def_p_name = profile_data[5] if profile_data else "Партнер"
            def_p_age = profile_data[6] if profile_data else 30
            def_p_gender = profile_data[7] if profile_data else "Женщина"
            def_p_role = profile_data[8] if profile_data else "Жена"
            def_p_traits = profile_data[9] if profile_data else ""
            
            p_name = st.text_input("Имя партнера", def_p_name)
            p_age = st.slider("Возраст партнера", 14, 90, def_p_age)
            p_gender = st.selectbox("Пол партнера", ["Мужчина", "Женщина"], index=0 if def_p_gender=="Мужчина" else 1)
            p_role = st.text_input("Роль партнера", def_p_role)
            p_traits = st.text_area("Особенности характера партнера", def_p_traits, height=70)

        save_profile_btn = st.form_submit_button("💾 Сохранить карточки")

        if save_profile_btn:
            try:
                with engine.begin() as conn:
                    conn.execute(text("DELETE FROM profiles WHERE user_id = :uid"), {"uid": user_id})
                    conn.execute(text("""
                        INSERT INTO profiles (user_id, user_name, user_age, user_gender, user_role, partner_name, partner_age, partner_gender, partner_role, partner_traits) 
                        VALUES (:uid, :un, :ua, :ug, :ur, :pn, :pa, :pg, :pr, :pt)
                    """), {
                        "uid": user_id, "un": u_name, "ua": u_age, "ug": u_gender, "ur": u_role,
                        "pn": p_name, "pa": p_age, "pg": p_gender, "pr": p_role, "pt": p_traits
                    })
                st.success("Карточки сохранены!")
                st.rerun()
            except Exception as e:
                st.error(f"Ошибка сохранения: {e}")

    st.divider()
    
    if "messages" in st.session_state and len(st.session_state.messages) > 1:
        chat_text = "История консультаций\n\n"
        for msg in st.session_state.messages:
            role_name = "👤 Вы" if msg["role"] == "user" else "👩‍⚕️ Психолог"
            chat_text += f"{role_name}:\n{msg['content']}\n\n"
            
        st.download_button(
            label="📥 Скачать историю чата",
            data=chat_text,
            file_name="family_chat_history.txt",
            mime="text/plain",
            use_container_width=True
        )

    if st.button("🗑️ Очистить историю чата", use_container_width=True):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM messages WHERE user_id = :uid"), {"uid": user_id})
        st.session_state.messages = []
        st.rerun()

# --- Работа с сообщениями ---
def load_messages(uid):
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT role, content FROM messages WHERE user_id = :uid ORDER BY created_at ASC"), {"uid": uid})
            return [{"role": row[0], "content": row[1]} for row in result]
    except:
        return []

if "messages" not in st.session_state:
    st.session_state.messages = load_messages(user_id)
    if not st.session_state.messages:
        welcome = "Здравствуйте! Давайте разберемся в вашей ситуации."
        st.session_state.messages = [{"role": "assistant", "content": welcome}]

def save_message(uid, role, content):
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO messages (user_id, role, content) VALUES (:uid, :role, :content)"), 
                         {"uid": uid, "role": role, "content": content})
    except:
        pass

# --- УМНАЯ ПАМЯТЬ (Суммаризация) ---
def get_smart_history(history):
    # Если история короткая (меньше 10 сообщений), возвращаем как есть
    if len(history) < 10:
        return history
    
    # Берем старые сообщения и делаем из них краткое резюме
    old_messages = history[:-4] # оставляем последние 4 сообщения без изменений
    summary_prompt = "Сделай краткое резюме (до 200 слов) этого диалога. О чем жалуется клиент, какие советы уже были даны, к чему пришли?"
    
    try:
        response = client.chat.completions.create(
            model="GigaChat-2",
            messages=[{"role": "system", "content": summary_prompt}] + old_messages
        )
        summary_text = response.choices[0].message.content
        
        # Возвращаем: системное резюме + последние 4 сообщения
        return [{"role": "assistant", "content": f"*(Справка: Краткое содержание предыдущего разговора: {summary_text})*"}] + history[-4:]
    except:
        return history # Если ошибка, просто возвращаем оригинал

# --- Вкладки ---
tab1, tab2 = st.tabs(["💬 Живой чат", "📝 Тесты"])

# ===== ВКЛАДКА 1: ЧАТ =====
with tab1:
    for message in st.session_state.messages:
        avatar = "👤" if message["role"] == "user" else "👩‍⚕️"
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])

    if prompt := st.chat_input("Опишите ситуацию..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        save_message(user_id, "user", prompt)
        
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)

        if check_safety(prompt):
            safety_msg = """
            ⚠️ **ВНИМАНИЕ!** Я — искусственный интеллект и не могу помочь в кризисной ситуации. 
            Пожалуйста, немедленно обратитесь к живым специалистам:
            
            🚨 **Единый номер экстренных служб:** 112
            📞 **Всероссийский телефон доверия:** 8-800-2000-122
            """
            with st.chat_message("assistant", avatar="👩‍⚕️"):
                st.error(safety_msg)
            st.session_state.messages.append({"role": "assistant", "content": safety_msg})
            save_message(user_id, "assistant", safety_msg)
            
        else:
            with st.chat_message("assistant", avatar="👩‍⚕️"):
                with st.spinner("Вспоминаю детали и анализирую..."):
                    system_prompt = f"""
                    Ты — профессиональный семейный психолог.
                    Ты общаешься с: {u_name} ({u_age} лет, {u_gender}, роль: {u_role}).
                    Его/ее партнер: {p_name} ({p_age} лет, {p_gender}, роль: {p_role}). 
                    Характер партнера: {p_traits}.
                    Твоя задача — давать советы с учетом психологии ОБОИХ людей. Не осуждай никого. 
                    """
                    
                    # Применяем умную память!
                    context_messages = get_smart_history(st.session_state.messages)
                    
                    try:
                        response = client.chat.completions.create(
                            model="GigaChat-2", 
                            messages=[{"role": "system", "content": system_prompt}] + context_messages,
                        )
                        answer = response.choices[0].message.content
                        st.markdown(answer)
                        st.session_state.messages.append({"role": "assistant", "content": answer})
                        save_message(user_id, "assistant", answer)
                    except Exception as e:
                        st.error(f"Ошибка: {e}")

# ===== ВКЛАДКА 2: ТЕСТЫ =====
with tab2:
    st.subheader("📝 Психологические тесты")
    test_choice = st.selectbox("Выберите тест:", ["Тест на языки любви", "Тест на конфликты"])
    
    if test_choice == "Тест на языки любви":
        st.write(f"**{u_name}**, выберите то, что для вас важнее всего:")
        u_love = st.radio("Ваш выбор:", ["Слова поддержки", "Время вместе", "Подарки", "Помощь в делах", "Объятия"], key="ulove")
        st.write(f"**{p_name}**, что важно для вас?")
        p_love = st.radio("Выбор партнера:", ["Слова поддержки", "Время вместе", "Подарки", "Помощь в делах", "Объятия"], key="plove")
        
        if st.button("Узнать совместимость"):
            with st.spinner("Анализирую..."):
                prompt = f"Он выбрал: {u_love}. Она/он выбрал: {p_love}. Проанализируй совместимость языков любви. Дай 3 совета."
                resp = client.chat.completions.create(model="GigaChat-2", messages=[{"role": "user", "content": prompt}])
                st.success("Результат:")
                st.write(resp.choices[0].message.content)
                
    elif test_choice == "Тест на конфликты":
        st.write("Как вы обычно ведете себя в ссоре?")
        u_conf = st.radio(f"Как действует **{u_name}**?", ["Кричу/доказываю", "Молчу/ухожу", "Спокойно обсуждаю"], key="uconf")
        p_conf = st.radio(f"Как действует **{p_name}**?", ["Кричу/доказываю", "Молчу/ухожу", "Спокойно обсуждаю"], key="pconf")
        
        if st.button("Проанализировать конфликты"):
            with st.spinner("Анализирую..."):
                prompt = f"Стиль при конфликте у первого: {u_conf}. У второго: {p_conf}. Как им не разругаться еще сильнее?"
                resp = client.chat.completions.create(model="GigaChat-2", messages=[{"role": "user", "content": prompt}])
                st.success("Результат:")
                st.write(resp.choices[0].message.content)
