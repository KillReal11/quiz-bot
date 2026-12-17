import logging
import random
import re
from functools import partial
from pathlib import Path

import redis
from environs import Env
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    CallbackContext,
    CommandHandler,
    ConversationHandler,
    Filters,
    MessageHandler,
    Updater,
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)

logger = logging.getLogger("tg_bot")

NEW_QUESTION, SOLUTION_ATTEMPT = range(2)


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


def start(update: Update, context: CallbackContext) -> int:
    user = update.effective_user
    keyboard = [
        ['Новый вопрос', 'Сдаться'],
        ['Мой счёт'],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    update.message.reply_markdown_v2(
        fr'Привет {user.mention_markdown_v2()}\!',
        reply_markup=reply_markup,
    )
    return NEW_QUESTION


def handle_new_question_request(update: Update, context: CallbackContext, db, questions) -> int:
    user_id = update.effective_user.id
    question = random.choice(list(questions))
    db.set(f"tg-{user_id}", question)
    update.message.reply_text(question)
    return SOLUTION_ATTEMPT


def handle_solution_attempt(update: Update, context: CallbackContext, db, questions) -> int:
    user_id = update.effective_user.id
    text = update.message.text

    db.set(f"tg-{user_id}-answer", text)
    saved_question = db.get(f"tg-{user_id}")
    correct_answer = questions[saved_question]
    if text.strip().lower() == get_short_answer(correct_answer):
        update.message.reply_text(
            "Правильно! Поздравляю! Для следующего вопроса нажми «Новый вопрос»."
        )
        return NEW_QUESTION

    update.message.reply_text("Неправильно… Попробуешь ещё раз?")
    return SOLUTION_ATTEMPT


def handle_surrender(update: Update, context: CallbackContext, db, questions) -> int:
    user_id = update.effective_user.id

    saved_question = db.get(f"tg-{user_id}")
    correct_answer = questions[saved_question]
    update.message.reply_text(f"Правильный ответ: {correct_answer}")

    return handle_new_question_request(update, context, db, questions)


def cancel(update: Update, context: CallbackContext) -> int:
    update.message.reply_text("До встречи!", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


def error(update: Update, context: CallbackContext):
    logger.warning('Действие "%s" упало с ошибкой "%s"', update, context.error)


def build_request_kwargs(proxy_url):
    request_kwargs = {"connect_timeout": 20.0, "read_timeout": 20.0}
    if proxy_url:
        request_kwargs["proxy_url"] = proxy_url
    return request_kwargs


def main():
    env = Env()
    env.read_env()

    db = redis.Redis.from_url(env.str("REDIS_URL"), decode_responses=True)
    questions = load_questions("quiz-questions")

    tg_token = env.str("TG_TOKEN")
    proxy_url = env.str("PROXY_HTTP", default=None)
    updater = Updater(tg_token, request_kwargs=build_request_kwargs(proxy_url))
    dispatcher = updater.dispatcher

    conv_handler = ConversationHandler(
            entry_points=[CommandHandler("start", start)],
            states={
                NEW_QUESTION: [
                    MessageHandler(
                        Filters.regex("^Новый вопрос$"),
                        partial(handle_new_question_request, db=db, questions=questions)),
                ],
                SOLUTION_ATTEMPT: [
                    MessageHandler(
                        Filters.regex("^Новый вопрос$"),
                        partial(handle_new_question_request, db=db, questions=questions)),
                    MessageHandler(
                        Filters.regex("^Сдаться$"),
                        partial(handle_surrender, db=db, questions=questions)),
                    MessageHandler(
                        Filters.text & ~Filters.command,
                        partial(handle_solution_attempt, db=db, questions=questions)),
                ],
            },
            fallbacks=[CommandHandler("cancel", cancel)],
        )

    dispatcher.add_handler(conv_handler)
    dispatcher.add_error_handler(error)

    updater.start_polling()

    updater.idle()


if __name__ == '__main__':
    main()
