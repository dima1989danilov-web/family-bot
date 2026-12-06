import streamlit as st
from openai import OpenAI

# Настраиваем страницу
st.set_page_config(page_title="Семейный помощник", layout="centered")
st.title("🤖 Семейный помощник")
st.warning("⚠️ **Важно:** Это не медицинская помощь. При острых ситуациях звоните 112 или психологам (8-800-2000-122).")

# Подключаемся к DeepSeek (ключ мы добавим чуть позже в настройках Streamlit)
client = OpenAI(
    api_key=st.secrets["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com"
)

# Сохраняем историю переписки в памяти сайта
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Здравствуйте! Я ваш помощник по семейным отношениям. С чем бы вы хотели поработать сегодня?"}]

# Показываем историю
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Поле ввода для пользователя
if prompt := st.chat_input("Задайте ваш вопрос..."):
    # Показываем вопрос
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Запрос к нейросети
    with st.chat_message("assistant"):
        with st.spinner("Думаю..."):
            # Системная инструкция для бота (как ему себя вести)
            system_prompt = "Ты — дружелюбный и эмпатичный помощник по семейным отношениям. Не ставь диагнозы, предлагай бережные советы и задавай наводящие вопросы. Если пользователь говорит о насилии или суициде, сразу выдавай номер 112."
            
            # Отправляем запрос в DeepSeek
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "system", "content": system_prompt}] + st.session_state.messages,
            )
            answer = response.choices[0].message.content
            st.markdown(answer)
            
    # Сохраняем ответ бота
    st.session_state.messages.append({"role": "assistant", "content": answer})
