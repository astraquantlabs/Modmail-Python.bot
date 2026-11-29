"""Small deterministic programming quiz catalogue."""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class QuizQuestion:
    prompt: str
    choices: tuple[str, ...]
    answer: str
    explanation: str

@dataclass(frozen=True)
class Quiz:
    topic: str
    questions: tuple[QuizQuestion, ...]

_QUIZZES = {
    "python-basics": Quiz(
        topic="Python basics",
        questions=(
            QuizQuestion(
                "Which built-in type stores an ordered, mutable collection?",
                ("tuple", "list", "frozenset", "str"),
                "b",
                "A list preserves item order and supports in-place changes.",
            ),
            QuizQuestion(
                "Which keyword defines a function?",
                ("class", "return", "def", "yield"),
                "c",
                "The def statement creates a function definition.",
            ),
            QuizQuestion(
                "What does dict.get('missing') return when no default is supplied?",
                ("KeyError", "None", "False", "Empty string"),
                "b",
                "dict.get returns None when the key is absent and no default is provided.",
            ),
        ),
    ),
}

def get_quiz(topic: str = "python-basics") -> Quiz | None:
    """Return a known quiz by case-insensitive topic slug."""
    return _QUIZZES.get(str(topic).strip().lower())

def grade_quiz(topic: str, question_index: int, answer: str) -> bool | None:
    """Return None for an unknown question, otherwise compare normalized choices."""
    quiz = get_quiz(topic)
    if quiz is None or not isinstance(question_index, int) or not 0 <= question_index < len(quiz.questions):
        return None
    return str(answer).strip().lower() == quiz.questions[question_index].answer
