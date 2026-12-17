import logging

import redis
import vk_api
from environs import Env
from vk_api.longpoll import VkEventType, VkLongPoll

from quiz_utils import load_questions
from vk_handlers import (
    create_keyboard,
    handle_new_question_request,
    handle_solution_attempt,
    handle_surrender,
    start,
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)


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
