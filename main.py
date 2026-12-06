import streamlit as st
from openai import OpenAI
import requests
import uuid
import urllib3
import httpx

# Отключаем предупреждения о сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(page_title="Семейный помощник", layout="centered", page_icon="🤖")
st.title("🤖 Семейный помощник")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112.")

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
        st.error(f"Ошибка авторизации: {e}")
        st.stop()

client = get_gigachat_client()

# === БОКОВАЯ ПАНЕЛЬ: КАРТОЧКА КЛИЕНТА ===
with st.sidebar:
    st.header("👤 Ваш профиль")
    st.write("Чтобы ИИ лучше вас понимал, расскажите о себе:")
    
    user_name = st.text_input("Как к вам обращаться?", "Друг")
    user_gender = st.selectbox("Ваш пол:", ["Мужчина", "Женщина"])
    user_age = st.slider("Ваш возраст:", 14, 90, 30)
    user_role = st.selectbox("Ваша роль в отношениях:", ["Муж", "Жена", "Партнер", "Партнерша", "Родитель"])
    partner_trait = st.text_input("Главная черта партнера (например: интроверт, вспыльчивый):", "не указано")
    
    st.divider()
    if st.button("🗑️ Очистить историю чата", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# === ИНИЦИАЛИЗАЦИЯ ИСТОРИИ ===
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": f"Здравствуйте, {user_name}! Я ваш семейный помощник. С учетом вашего профиля, я буду давать советы, подходящие для вашей ситуации. С чего начнем?"}]

# === ВКЛАДКИ ===
tab1, tab2 = st.tabs(["💬 Живой чат", "📝 Тесты и практики"])

# --- ВКЛАДКА 1: ЧАТ ---
with tab1:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Опишите вашу ситуацию..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Анализирую вашу ситуацию..."):
                # Формируем "умный" системный промпт на основе профиля
                system_prompt = f"""
                Ты — профессиональный, но дружелюбный семейный психолог.
                Ты общаешься с человеком по имени {user_name}.
                Пол: {user_gender}. Возраст: {user_age} лет. Роль в отношениях: {user_role}.
                Известная черта партнера: {partner_trait}.
                
                Твои правила:
                1. Подстраивай сложность и тон под возраст {user_age} лет.
                2. Давай советы, учитывая роль {user_role} и черты партнера.
                3. Не ставь диагнозы, задавай наводящие вопросы.
                4. Если ситуация сложная (измена, насилие), рекомендуй обратиться к живому специалисту.
                5. Если уместно, мягко предлагай пройти тесты во вкладке "Тесты и практики" (например, если речь о недопонимании — предложи тест на языки любви).
                """
                
                try:
                    response = client.chat.completions.create(
                        model="GigaChat-2", 
                        messages=[{"role": "system", "content": system_prompt}] + st.session_state.messages,
                    )
                    answer = response.choices[0].message.content
                    st.markdown(answer)
                    st.session_state.messages.append({"role": "assistant", "content": answer})
                except Exception as e:
                    st.error(f"Произошла ошибка: {e}")

# --- ВКЛАДКА 2: ТЕСТЫ ---
with tab2:
    st.subheader("Психологические тесты и практики")
    st.write("Выберите тест, чтобы лучше узнать себя или партнера.")
    
    # Выбор теста
    test_choice = st.selectbox(
        "Выберите тест:", 
        ["Тест на стиль поведения в конфликте", "Тест на 5 языков любви (для пар)", "Упражнение: Я-сообщения"]
    )
    
    if test_choice == "Тест на стиль поведения в конфликте":
        with st.form("conflict_test"):
            q1 = st.radio("1. Когда возникает спор, вы предпочитаете:", ["Сразу обсуждать", "Уйти в себя", "Громко доказывать"])
            q2 = st.radio("2. Что для вас важнее:", ["Понять партнера", "Сохранить мир", "Победить"])
            submitted = st.form_submit_button("Проанализировать ответы")
            
            if submitted:
                with st.spinner("Анализирую..."):
                    test_prompt = f"Клиент ({user_name}, {user_age} лет, {user_role}) прошел тест на конфликты. Ответ 1: {q1}. Ответ 2: {q2}. Дай профессиональный психологический анализ и 3 совета."
                    resp = client.chat.completions.create(model="GigaChat-2", messages=[{"role": "user", "content": test_prompt}])
                    st.success("Результат:")
                    st.write(resp.choices[0].message.content)

    elif test_choice == "Тест на 5 языков любви (для пар)":
        st.info("Этот тест поможет понять, как ваш партнер выражает любовь.")
        st.write("Попросите партнера выбрать, что для него важнее:")
        love_lang = st.radio("Что для вас важнее всего?", ["Слова поддержки", "Время вместе", "Подарки", "Помощь в делах", "Объятия и прикосновения"])
        if st.button("Узнать, как это применить"):
             with st.spinner("Думаю..."):
                prompt = f"Клиент ({user_role}) выбрал язык любви: {love_lang}. Объясни, как ему и его партнеру использовать это знание для укрепления отношений."
                resp = client.chat.completions.create(model="GigaChat-2", messages=[{"role": "user", "content": prompt}])
                st.write(resp.choices[0].message.content)
                
    elif test_choice == "Упражнение: Я-сообщения":
        st.info("Практика для экологичного выражения негативных чувств без ссор.")
        st.write("Вместо: «Ты меня никогда не слушаешь!»")
        st.write("Попробуйте: «Я чувствую себя одиноко, когда не могу поделиться с тобой, потому что мне важна наша связь».")
        st.write("Напишите свою ситуацию, а ИИ поможет переформулировать её в 'Я-сообщение':")
        user_situation = st.text_area("Опишите, что вас злит в поведении партнера:")
        if st.button("Переформулировать"):
             if user_situation:
                 with st.spinner("Составляю..."):
                     prompt = f"Переформулируй эту претензию в мягкое 'Я-сообщение' по схеме: 'Я чувствую [эмоция], когда [ситуация], потому что [потребность]'. Претензия: {user_situation}"
                     resp = client.chat.completions.create(model="GigaChat-2", messages=[{"role": "user", "content": prompt}])
                     st.success("Ваше 'Я-сообщение':")
                     st.write(resp.choices[0].message.content)
