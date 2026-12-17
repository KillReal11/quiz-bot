import re
from pathlib import Path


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