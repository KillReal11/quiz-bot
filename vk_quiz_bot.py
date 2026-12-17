import logging
import random
import re
from pathlib import Path

import redis
import vk_api
from environs import Env
from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from vk_api.longpoll import VkEventType, VkLongPoll
from vk_api.utils import get_random_id

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)

logger = logging.getLogger("vk_bot")


def parse_questions_file(path) -> dict:
    with open(path, "r", encoding="KOI8-R") as file:
        questions_text_blocks = [part.strip() for part in file.read().split("\n\n")]

    questions = {}
    for number, question in enumerate(questions_text_blocks):
        if question.startswith("Вопрос") and number + 1 < len(questions_text_blocks):
            answer = questions_text_blocks[number + 1]
            if answer.startswith("Ответ"):
                question_text = question.split(":\n", 1)[1].replace("\n", " ")
                answer_text = answer.split(":\n", 1)[1].replace("\n", " ")
                questions[question_text] = answer_text
    return questions


def load_questions(folder) -> dict:
    questions = {}
    for path in sorted(Path(folder).glob("*.txt")):
        questions.update(parse_questions_file(path))
    return questions


def get_short_answer(answer: str) -> str:
    return re.split(r"[.(]", answer)[0].strip().lower()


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


def main():
    env = Env()
    env.read_env()

    db = redis.Redis.from_url(env.str("REDIS_URL"), decode_responses=True)
    questions = load_questions("quiz-questions")

    vk_session = vk_api.VkApi(token=env.str("VK_TOKEN"))
    vk = vk_session.get_api()
    longpoll = VkLongPoll(vk_session)
    keyboard = create_keyboard()

    for event in longpoll.listen():
        if event.type != VkEventType.MESSAGE_NEW or not event.to_me:
            continue

        text = event.text

        if text.lower() in ("начать", "start"):
            start(event, vk, keyboard)
        elif text == "Новый вопрос":
            handle_new_question_request(event, vk, keyboard, db, questions)
        elif text == "Сдаться":
            handle_surrender(event, vk, keyboard, db, questions)
        else:
            handle_solution_attempt(event, vk, keyboard, db, questions)


if __name__ == '__main__':
    main()
