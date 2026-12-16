import pytest

from app.services.analysis import analyze


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Мне очень понравился концерт, я в восторге!", "positive"),
        ("Ужасный сервис, всё очень плохо.", "negative"),
        ("В библиотеке три этажа и читальный зал.", "neutral"),
        ("Я не люблю этот фильм", "negative"),
        ("Я люблю этот фильм", "positive"),
        ("Не могу не радоваться", "positive"),
        ("Отлично, сервер опять упал", "negative"),
        ("Отлично, сервер снова работает", "positive"),
    ],
)
def test_sentiment(text, expected):
    assert analyze(text)["sentiment"] == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Вечер на море", "0+"),
        ("Python 3.12+ и FastAPI", "0+"),
        ("Версия 2.18+ для аудитории 6+", "6+"),
        ("Фильм 16+", "16+"),
        ("Книга 12+. В сюжете есть насилие.", "16+"),
        ("Сказка про испуганного зайца", "6+"),
        ("В фильме есть драка", "12+"),
        ("Статья про алкоголь", "16+"),
        ("Алкоголь и наркотики", "18+"),
    ],
)
def test_age(text, expected):
    assert analyze(text)["age_rating"] == expected


@pytest.mark.parametrize(
    "title",
    [
        "Как я убил процесс Python",
        "Как я убил вечер на настройку Docker",
        "Смертельная скука",
        "Война и мир",
    ],
)
def test_figurative_language(title):
    assert analyze(title)["age_rating"] == "0+"
    assert analyze(title + ". В следующей главе описана драка.")["age_rating"] == "12+"
