import streamlit as st
from openai import OpenAI
import requests
import uuid
import urllib3
import httpx

# Отключаем предупреждения о сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Настраиваем страницу
st.set_page_config(page_title="Семейный помощник", layout="centered", page_icon="🤖")
st.title("🤖 Семейный помощник")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112 или психологам (8-800-2000-122).")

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

        return OpenAI(
            api_key=access_token,
            base_url="https://api.giga.chat/v1", 
            http_client=http_client 
        )
    except Exception as e:
        st.error(f"Ошибка авторизации: Проверьте ключ GIGACHAT_AUTH_KEY. Текст ошибки: {e}")
        st.stop()

client = get_gigachat_client()

# --- Боковая панель (слева) ---
with st.sidebar:
    st.header("Настройки")
    if st.button("🗑️ Очистить историю чата"):
        st.session_state.messages = [{"role": "assistant", "content": "Здравствуйте! Я ваш помощник по семейным отношениям. С чем бы вы хотели поработать сегодня?"}]
        st.rerun() # Перезапускаем страницу, чтобы обновить чат

# Сохраняем историю переписки
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Здравствуйте! Я ваш помощник по семейным отношениям. С чем бы вы хотели поработать сегодня?"}]

# --- Создаем две вкладки ---
tab1, tab2 = st.tabs(["💬 Чат с ИИ", "📝 Пройти тест"])

# ================= ВКЛАДКА 1: ЧАТ =================
with tab1:
    # Показываем историю
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Поле ввода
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
                    st.error(f"Произошла ошибка: {e}")

# ================= ВКЛАДКА 2: ТЕСТ =================
with tab2:
    st.subheader("Тест: Как вы ведете себя в конфликте?")
    st.write("Ответьте на 3 вопроса, чтобы нейросеть проанализировала вашу стратегию поведения.")
    
    # Создаем форму, чтобы ответы отправлялись только по нажатию кнопки
    with st.form("my_test"):
        q1 = st.radio("1. Когда возникает спор, вы предпочитаете:", 
                      ["Сразу обсуждать проблему", "Уйти в себя и помолчать", "Громко доказывать свою правоту"])
        q2 = st.radio("2. Что для вас важнее в ссоре?", 
                      ["Понять точку зрения партнера", "Сохранить мир любой ценой", "Победить в споре"])
        q3 = st.radio("3. Как вы реагируете на критику в свой адрес?", 
                      ["Спокойно анализирую", "Обижаюсь и закрываюсь", "Начинаю критиковать в ответ"])
        
        submitted = st.form_submit_button("Узнать результат")
        
        if submitted:
            with st.spinner("Анализирую ваши ответы..."):
                # Формируем промпт для нейросети на основе ответов
                test_prompt = f"""
                Пользователь прошел тест на стиль поведения в конфликте.
                Ответ на вопрос 1: {q1}
                Ответ на вопрос 2: {q2}
                Ответ на вопрос 3: {q3}
                
                Ты — семейный психолог. Проанализируй эти ответы.
                1. Определи стиль поведения (например, избегающий, агрессивный, ассертивный).
                2. Дай 3 конкретных и мягких совета, как улучшить общение.
                3. Задай один вопрос для размышления.
                Пиши дружелюбно, без осуждения.
                """
                try:
                    response = client.chat.completions.create(
                        model="GigaChat-2",
                        messages=[{"role": "user", "content": test_prompt}],
                    )
                    st.success("Анализ завершен!")
                    st.markdown("### Ваш результат:")
                    st.markdown(response.choices[0].message.content)
                except Exception as e:
                    st.error(f"Ошибка при анализе теста: {e}")
