"""Две оценки текста: тональность и рекомендуемая возрастная маркировка."""

import csv
import re
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.svm import LinearSVC

# Минимальный разрыв между двумя лучшими оценками LinearSVC.
MIN_MARGIN = 0.05


def normalize(text: str) -> str:
    text = text.lower().replace("ё", "е")
    # Сначала раскрываем двойное отрицание «не могу не радоваться».
    text = re.sub(r"\bне\s+(?:могу|можем|может|могут)\s+не\s+", "", text)
    # Символьные признаки теряют одиночное «не» перед словом.
    text = re.sub(
        r"\bне\s+(?:очень\s+)?(?:понрав\w*|нрав\w*|хорош\w*|рад\w*|довол\w*|люблю|любим\b|любит\b)",
        "разочарование",
        text,
    )
    return re.sub(r"\b(?:мне|очень|это|этот|было|так|всё|все)\b", " ", text)


@lru_cache(maxsize=1)
def train() -> Pipeline:
    with Path(__file__).with_name("examples.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    # Фрагменты слов позволяют учитывать разные окончания русских слов.
    model = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
        LinearSVC(random_state=7, class_weight="balanced"),
    )
    return model.fit([normalize(row["text"]) for row in rows], [row["sentiment"] for row in rows])


# Исключаем только конкретное выражение, чтобы не пропустить другие слова в статье.
FIGURATIVE = re.compile(
    r"\b(?:убил[аи]?\s+(?:процесс\w*|вечер|время)|смертельн\w*\s+скук\w*|война и мир)\b"
)

AGE_RULES = [
    (
        "18+",
        (
            r"\b(?:18\+|порногра|наркотик|героин\b|кокаин|суицид|самоубийств|эротик|"
            r"секс\b|сексуальн|изнасил|пытк|расчлен|нецензурн|жесток\w* насили)"
        ),
    ),
    (
        "16+",
        r"\b(?:16\+|насили|убийств|убил|убит|кровав|алкогол|водк|курени|сигарет|табак|пив[оа]\b|жесток)",
    ),
    (
        "12+",
        r"\b(?:12\+|драк[аиуе]|войн[аыуеой]|страшн|ужасов|кровь|крови|смерт|преступлен|ограблен)",
    ),
    ("6+", r"\b(?:6\+|испуг|опасност|пугающ|страх\b|ссор|грустн)"),
]


def analyze(text: str) -> dict[str, str]:
    text = " ".join(text.lower().replace("ё", "е").split())
    literal = FIGURATIVE.sub(" ", text)
    # В «3.12+» число после точки относится к версии программы.
    literal = re.sub(r"(?<=\d\.)\d+\+", " ", literal)
    rating = next((age for age, pattern in AGE_RULES if re.search(pattern, literal)), "0+")
    model = train()
    scores = model.decision_function([normalize(text)])[0]
    best, second = sorted(scores, reverse=True)[:2]
    # При слабом сигнале оставляем нейтральную оценку.
    sentiment = str(model.classes_[scores.argmax()]) if best - second >= MIN_MARGIN else "neutral"
    return {"sentiment": sentiment, "age_rating": rating}
