"""Простой генератор текста («рыбы») на медицинскую тематику — для наполнения демо-страниц.

Результат детерминирован (задаётся seed), поэтому страница выглядит одинаково при каждой загрузке.
"""
import random

WORDS = (
    'здоровье пациент приём врач диагностика обследование лечение профилактика анализ консультация '
    'терапия кардиология неврология хирургия рекомендация назначение процедура вакцинация осмотр '
    'результат заключение специалист клиника кабинет оборудование забота качество безопасность '
    'своевременный современный внимательный комплексный индивидуальный профессиональный доступный '
    'регулярно тщательно бережно эффективно точно быстро удобно подробно'
).split()


def sentence(rng, min_words=6, max_words=12):
    n = rng.randint(min_words, max_words)
    text = ' '.join(rng.choice(WORDS) for _ in range(n))
    return text[0].upper() + text[1:] + '.'


def paragraph(seed=1, sentences=3):
    rng = random.Random(seed)
    return ' '.join(sentence(rng) for _ in range(sentences))


def title(seed=1, words=3):
    rng = random.Random(seed)
    text = ' '.join(rng.choice(WORDS) for _ in range(words))
    return text[0].upper() + text[1:]


def paragraphs(count, seed=1):
    return [paragraph(seed + i) for i in range(count)]
