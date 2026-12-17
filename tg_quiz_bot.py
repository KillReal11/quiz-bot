import logging
from functools import partial

import redis
from environs import Env
from telegram.ext import (
    CommandHandler,
    ConversationHandler,
    Filters,
    MessageHandler,
    Updater,
)

from quiz_utils import load_questions
from tg_handlers import (
    NEW_QUESTION,
    SOLUTION_ATTEMPT,
    cancel,
    error,
    handle_new_question_request,
    handle_solution_attempt,
    handle_surrender,
    start,
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)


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
