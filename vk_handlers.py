import random

from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from vk_api.utils import get_random_id

from quiz_utils import get_short_answer


def create_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button("Новый вопрос", color=VkKeyboardColor.PRIMARY)
    keyboard.add_button("Сдаться", color=VkKeyboardColor.NEGATIVE)

    keyboard.add_line()
    keyboard.add_button("Мой счёт", color=VkKeyboardColor.SECONDARY)
    return keyboard


def send_message(vk, user_id, text, keyboard):
    vk.messages.send(
        peer_id=user_id,
        random_id=get_random_id(),
        keyboard=keyboard.get_keyboard(),
        message=text,
    )


def start(event, vk, keyboard):
    send_message(vk, event.user_id, "Привет! Я бот для викторин!", keyboard)


def handle_new_question_request(event, vk, keyboard, db, questions):
    user_id = event.user_id
    question = random.choice(list(questions))
    db.set(f"vk-{user_id}", question)
    send_message(vk, user_id, question, keyboard)


def handle_solution_attempt(event, vk, keyboard, db, questions):
    user_id = event.user_id
    text = event.text

    saved_question = db.get(f"vk-{user_id}")
    if saved_question is None:
        send_message(vk, user_id, "Для начала нажми «Новый вопрос».", keyboard)
        return

    db.set(f"vk-{user_id}-answer", text)
    correct_answer = questions[saved_question]

    if text.strip().lower() == get_short_answer(correct_answer):
        db.delete(f"vk-{user_id}")
        send_message(
            vk,
            user_id,
            "Правильно! Поздравляю! Для следующего вопроса нажми «Новый вопрос».",
            keyboard,
        )
    else:
        send_message(vk, user_id, "Неправильно… Попробуешь ещё раз?", keyboard)


def handle_surrender(event, vk, keyboard, db, questions):
    user_id = event.user_id

    saved_question = db.get(f"vk-{user_id}")
    if saved_question is None:
        send_message(vk, user_id, "Для начала нажми «Новый вопрос».", keyboard)
        return

    correct_answer = questions[saved_question]
    send_message(vk, user_id, f"Правильный ответ: {correct_answer}", keyboard)

    handle_new_question_request(event, vk, keyboard, db, questions)