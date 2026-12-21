"""Генератор картинок, звука, субтитров, документа и иконки сайта для страницы /html-demo/.

Запуск из корня проекта:  python tools/make_html_assets.py
Нужны Pillow и ffmpeg. Результат — папка static/demo/ и static/img/ (готовые файлы уже в проекте).
"""
import math
import pathlib
import shutil
import struct
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEMO = ROOT / 'static' / 'demo'
IMG = ROOT / 'static' / 'img'
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
BLUE, DARK = (13, 110, 253), (12, 45, 87)


def hero(width):
    """Адаптивный баннер: градиент + крест + надпись (одна картинка в нескольких размерах)."""
    h = width * 5 // 12
    img = Image.new('RGB', (width, h), BLUE)
    d = ImageDraw.Draw(img)
    for x in range(width):
        t = x / width
        d.line([(x, 0), (x, h)], fill=(int(13 + (12 - 13) * t), int(110 + (45 - 110) * t), int(253 + (87 - 253) * t)))
    r = h // 4
    cx, cy, t = width * 4 // 5, h // 2, h // 12
    d.rounded_rectangle([cx - t, cy - r, cx + t, cy + r], t // 2, fill='white')
    d.rounded_rectangle([cx - r, cy - t, cx + r, cy + t], t // 2, fill='white')
    d.text((width // 14, h // 3), 'Здоровье', font=ImageFont.truetype(BOLD, width // 10), fill='white')
    d.text((width // 14, h // 3 + width // 8), 'медицинский центр', font=ImageFont.truetype(BOLD, width // 22), fill=(200, 220, 255))
    return img


def tone_wav(path):
    """Короткая мелодия (до-ре-ми-фа-соль) — синтезированный звук."""
    rate, notes = 22050, [261.6, 293.7, 329.6, 349.2, 392.0, 349.2, 329.6, 261.6]
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        for f in notes:
            n = int(rate * 0.4)
            for i in range(n):
                env = min(1, i / 400, (n - i) / 800)
                w.writeframes(struct.pack('<h', int(9000 * env * math.sin(2 * math.pi * f * i / rate))))


def main():
    for d in (DEMO, IMG):
        d.mkdir(parents=True, exist_ok=True)
    for w in (480, 800, 1200):
        im = hero(w)
        im.save(DEMO / f'hero-{w}.jpg', quality=85)
        im.save(DEMO / f'hero-{w}.webp', quality=80)
    # фигура
    fig = Image.new('RGB', (600, 360), (240, 247, 255))
    d = ImageDraw.Draw(fig)
    for i, v in enumerate([40, 70, 55, 90, 120]):
        d.rectangle([60 + i * 100, 320 - v * 2, 130 + i * 100, 320], fill=BLUE)
    d.text((20, 15), 'Приёмы по месяцам (условные данные)', font=ImageFont.truetype(BOLD, 22), fill=DARK)
    fig.save(DEMO / 'figure-chart.png')

    # иконки сайта
    ico = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(ico)
    d.rounded_rectangle([0, 0, 255, 255], 56, fill=BLUE)
    d.rounded_rectangle([100, 40, 156, 216], 14, fill='white')
    d.rounded_rectangle([40, 100, 216, 156], 14, fill='white')
    ico.save(IMG / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])
    ico.resize((32, 32), Image.LANCZOS).save(IMG / 'favicon-32.png')
    ico.resize((180, 180), Image.LANCZOS).save(IMG / 'apple-touch-icon.png')
    (IMG / 'favicon.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0d6efd"/>'
        '<path fill="#fff" d="M25 10h14v15h15v14H39v15H25V39H10V25h15z"/></svg>', encoding='utf-8')
    hero(1200).crop((0, 0, 1200, 630)).save(IMG / 'og-image.png')

    # звук
    wav = DEMO / 'melody.wav'
    tone_wav(wav)
    for ext, codec in (('mp3', 'libmp3lame'), ('ogg', 'libvorbis')):
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(wav), '-c:a', codec, str(DEMO / f'melody.{ext}')], check=True)
    wav.unlink()

    # видео и постер из демо-ролика
    src = ROOT / 'seed_media' / 'company' / 'promo.mp4'
    shutil.copyfile(src, DEMO / 'promo.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(src), '-vf', 'scale=640:-1', '-vframes', '1',
                    str(DEMO / 'promo-poster.jpg')], check=True)
    (DEMO / 'promo.ru.vtt').write_text(
        'WEBVTT\n\n00:00.000 --> 00:02.000\nМедицинский центр «Здоровье»\n\n00:02.000 --> 00:04.000\nЗаботимся о вас каждый день\n',
        encoding='utf-8')

    # документ для скачивания (PDF из картинки-страницы)
    page = Image.new('RGB', (595, 842), 'white')
    d = ImageDraw.Draw(page)
    f, fb = ImageFont.truetype(BOLD, 16), ImageFont.truetype(BOLD, 26)
    d.text((50, 60), 'Памятка пациента', font=fb, fill=DARK)
    for i, line in enumerate(['1. Возьмите паспорт и полис.', '2. Приходите за 10 минут до приёма.',
                              '3. Анализы натощак: не есть за 8 часов.', '4. Отмена записи — в личном кабинете.']):
        d.text((50, 130 + i * 34), line, font=f, fill='black')
    page.save(DEMO / 'pamyatka.pdf', 'PDF', resolution=72)
    print('Готово:', DEMO, IMG)


if __name__ == '__main__':
    main()
