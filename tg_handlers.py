import logging
import random
from enum import Enum

from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import CallbackContext, ConversationHandler

from quiz_utils import get_short_answer

logger = logging.getLogger("tg_bot")


class State(Enum):
    NEW_QUESTION = 1
    SOLUTION_ATTEMPT = 2


def start(update: Update, context: CallbackContext) -> State:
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
    return State.NEW_QUESTION


def handle_new_question_request(update: Update, context: CallbackContext, db, questions) -> State:
    user_id = update.effective_user.id
    question = random.choice(list(questions))
    db.set(f"tg-{user_id}", question)
    update.message.reply_text(question)
    return State.SOLUTION_ATTEMPT


def handle_solution_attempt(update: Update, context: CallbackContext, db, questions) -> State:
    user_id = update.effective_user.id
    text = update.message.text

    db.set(f"tg-{user_id}-answer", text)
    saved_question = db.get(f"tg-{user_id}")
    correct_answer = questions[saved_question]
    if text.strip().lower() == get_short_answer(correct_answer):
        update.message.reply_text(
            "Правильно! Поздравляю! Для следующего вопроса нажми «Новый вопрос»."
        )
        return State.NEW_QUESTION

    update.message.reply_text("Неправильно… Попробуешь ещё раз?")
    return State.SOLUTION_ATTEMPT


def handle_surrender(update: Update, context: CallbackContext, db, questions) -> State:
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