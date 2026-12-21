"""Генерирует демонстрационные изображения в папку seed_media/ (логотип, баннеры, партнёры,
условные портреты врачей и сотрудников, картинки новостей, рекламный ролик).

Запуск из корня проекта:  python tools/make_demo_media.py
Нужны Pillow и (для ролика) ffmpeg. Готовые файлы уже лежат в seed_media/, повторный запуск не обязателен.
Портреты — стилизованные иллюстрации, не фотографии реальных людей; настоящие фото загружаются в админке.
"""
import pathlib
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'seed_media'
FONT_BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BLUE, DARK, GREEN = (13, 110, 253), (12, 45, 87), (25, 135, 84)


def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def gradient(size, c1, c2, horizontal=True):
    w, h = size
    img = Image.new('RGB', size, c1)
    px = ImageDraw.Draw(img)
    n = w if horizontal else h
    for i in range(n):
        t = i / max(n - 1, 1)
        color = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
        px.line([(i, 0), (i, h)] if horizontal else [(0, i), (w, i)], fill=color)
    return img


def cross(draw, cx, cy, r, color):
    t = r // 3
    draw.rounded_rectangle([cx - t, cy - r, cx + t, cy + r], t // 2, fill=color)
    draw.rounded_rectangle([cx - r, cy - t, cx + r, cy + t], t // 2, fill=color)


def save(img, *parts, **kw):
    path = OUT.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True, **kw)
    return path


# ---------------------------------------------------------------- логотип
def logo():
    s = 4
    img = Image.new('RGBA', (700 * s, 200 * s), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([10 * s, 10 * s, 190 * s, 190 * s], fill=BLUE)
    cross(d, 100 * s, 100 * s, 62 * s, (255, 255, 255))
    d.text((215 * s, 36 * s), 'Здоровье', font=font(76 * s), fill=DARK)
    d.text((219 * s, 134 * s), 'МЕДИЦИНСКИЙ ЦЕНТР', font=font(30 * s, False), fill=BLUE)
    return img.resize((700, 200), Image.LANCZOS)


# ---------------------------------------------------------------- баннеры
def banner(title, subtitle, c1, c2, accent, kind):
    w, h = 1400, 420
    img = gradient((w, h), c1, c2)
    d = ImageDraw.Draw(img, 'RGBA')
    for i, (x, y, r) in enumerate([(1300, 80, 190), (1390, 330, 140), (1130, 390, 100)]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 28 + i * 8))
    cross(d, 1250, 210, 95, (255, 255, 255, 235))
    if kind == 'heart':
        d.ellipse([1150, 95, 1215, 160], fill=accent)
    d.text((70, 100), title, font=font(50), fill='white')
    d.text((72, 190), subtitle, font=font(28, False), fill=(235, 244, 255))
    d.rounded_rectangle([72, 285, 372, 345], 30, fill='white')
    d.text((105, 297), 'Записаться', font=font(30), fill=c1)
    return img


# ---------------------------------------------------------------- партнёры
def partner_logo(name, color, shape):
    s = 3
    img = Image.new('RGBA', (320 * s, 120 * s), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    cx, cy = 60 * s, 60 * s
    if shape == 'circle':
        d.ellipse([20 * s, 20 * s, 100 * s, 100 * s], fill=color)
        d.ellipse([42 * s, 42 * s, 78 * s, 78 * s], fill='white')
    elif shape == 'square':
        d.rounded_rectangle([22 * s, 22 * s, 98 * s, 98 * s], 14 * s, fill=color)
        d.polygon([(40 * s, 78 * s), (60 * s, 38 * s), (80 * s, 78 * s)], fill='white')
    elif shape == 'cross':
        cross(d, cx, cy, 40 * s, color)
    elif shape == 'hex':
        d.regular_polygon((cx, cy, 42 * s), 6, fill=color)
        d.ellipse([46 * s, 46 * s, 74 * s, 74 * s], fill='white')
    elif shape == 'drop':
        d.ellipse([28 * s, 42 * s, 92 * s, 100 * s], fill=color)
        d.polygon([(60 * s, 14 * s), (34 * s, 62 * s), (86 * s, 62 * s)], fill=color)
    else:
        d.pieslice([20 * s, 20 * s, 100 * s, 100 * s], 90, 270, fill=color)
        d.pieslice([20 * s, 20 * s, 100 * s, 100 * s], 270, 450, fill=(120, 130, 145))
    d.text((115 * s, 40 * s), name, font=font(28 * s), fill=DARK)
    return img.resize((320, 120), Image.LANCZOS)


# ---------------------------------------------------------------- портреты
def portrait(skin, hair, hair_style, coat, bg, female, glasses=False):
    s = 2
    size = 400 * s
    img = gradient((size, size), bg[0], bg[1], horizontal=False)
    d = ImageDraw.Draw(img)
    cx = size // 2
    # плечи и халат
    d.ellipse([cx - 175 * s, 290 * s, cx + 175 * s, 520 * s], fill=coat)
    d.polygon([(cx - 55 * s, 300 * s), (cx, 400 * s), (cx + 55 * s, 300 * s)], fill=(235, 240, 248))
    d.polygon([(cx - 40 * s, 300 * s), (cx, 385 * s), (cx - 70 * s, 400 * s)], fill=(255, 255, 255))
    d.polygon([(cx + 40 * s, 300 * s), (cx, 385 * s), (cx + 70 * s, 400 * s)], fill=(255, 255, 255))
    # стетоскоп
    d.arc([cx - 62 * s, 320 * s, cx + 62 * s, 440 * s], 20, 160, fill=(60, 70, 85), width=6 * s)
    d.ellipse([cx + 48 * s, 400 * s, cx + 72 * s, 424 * s], fill=(60, 70, 85))
    # шея и голова
    d.rectangle([cx - 28 * s, 250 * s, cx + 28 * s, 310 * s], fill=skin)
    if hair_style == 'long':
        d.ellipse([cx - 100 * s, 70 * s, cx + 100 * s, 330 * s], fill=hair)
        d.rectangle([cx - 100 * s, 190 * s, cx + 100 * s, 330 * s], fill=hair)
    d.ellipse([cx - 78 * s, 100 * s, cx + 78 * s, 275 * s], fill=skin)
    if hair_style == 'short':
        d.pieslice([cx - 84 * s, 86 * s, cx + 84 * s, 230 * s], 180, 360, fill=hair)
    elif hair_style == 'long':
        d.pieslice([cx - 84 * s, 86 * s, cx + 84 * s, 236 * s], 180, 360, fill=hair)
    elif hair_style == 'bald':
        d.arc([cx - 84 * s, 90 * s, cx + 84 * s, 200 * s], 200, 340, fill=hair, width=10 * s)
    elif hair_style == 'bun':
        d.ellipse([cx - 38 * s, 52 * s, cx + 38 * s, 118 * s], fill=hair)
        d.pieslice([cx - 84 * s, 86 * s, cx + 84 * s, 230 * s], 180, 360, fill=hair)
    # лицо
    for dx in (-30, 30):
        d.ellipse([cx + (dx - 9) * s, 178 * s, cx + (dx + 9) * s, 194 * s], fill=(40, 40, 50))
        d.ellipse([cx + (dx - 3) * s, 181 * s, cx + (dx + 1) * s, 185 * s], fill='white')
    d.arc([cx - 30 * s, 205 * s, cx + 30 * s, 245 * s], 20, 160, fill=(150, 70, 70), width=4 * s)
    d.line([cx, 195 * s, cx - 4 * s, 218 * s], fill=tuple(max(c - 40, 0) for c in skin), width=3 * s)
    if glasses:
        for dx in (-30, 30):
            d.ellipse([cx + (dx - 18) * s, 168 * s, cx + (dx + 18) * s, 204 * s], outline=(50, 50, 60), width=4 * s)
        d.line([cx - 12 * s, 186 * s, cx + 12 * s, 186 * s], fill=(50, 50, 60), width=4 * s)
    if not female and hair_style != 'long':
        d.arc([cx - 50 * s, 208 * s, cx + 50 * s, 268 * s], 40, 140, fill=hair, width=5 * s)
    return img.resize((400, 400), Image.LANCZOS)


# ---------------------------------------------------------------- новости
def news_image(title, c1, c2, symbol):
    w, h = 800, 450
    img = gradient((w, h), c1, c2)
    d = ImageDraw.Draw(img, 'RGBA')
    d.ellipse([480, -80, 900, 340], fill=(255, 255, 255, 35))
    d.ellipse([-80, 260, 300, 560], fill=(255, 255, 255, 28))
    if symbol == 'heart':
        d.ellipse([545, 150, 630, 235], fill=(255, 255, 255, 235))
        d.ellipse([620, 150, 705, 235], fill=(255, 255, 255, 235))
        d.polygon([(550, 210), (700, 210), (627, 310)], fill=(255, 255, 255, 235))
    elif symbol == 'ecg':
        pts = [(520, 230), (580, 230), (605, 160), (640, 310), (670, 200), (695, 230), (770, 230)]
        d.line(pts, fill=(255, 255, 255, 240), width=12, joint='curve')
    else:
        cross(d, 650, 220, 80, (255, 255, 255, 235))
    words = title.split(' ', 1)
    for i, line in enumerate(words):
        d.text((50, 150 + i * 62), line, font=font(48), fill='white')
    return img


def make_video():
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        print('ffmpeg не найден, ролик пропущен')
        return
    frames = OUT / '_frames'
    frames.mkdir(exist_ok=True)
    banners = sorted((OUT / 'banners').glob('*.jpg'))
    for i, p in enumerate(banners):
        Image.open(p).convert('RGB').resize((1280, 384), Image.LANCZOS).save(frames / f'f{i}.png')
    cmd = [ffmpeg, '-y', '-loglevel', 'error']
    for i in range(len(banners)):
        cmd += ['-loop', '1', '-t', '3', '-i', str(frames / f'f{i}.png')]
    filt = ''.join(f'[{i}:v]' for i in range(len(banners))) + f'concat=n={len(banners)}:v=1:a=0,format=yuv420p[v]'
    target = OUT / 'company' / 'promo.mp4'
    target.parent.mkdir(parents=True, exist_ok=True)
    cmd += ['-filter_complex', filt, '-map', '[v]', '-r', '24', '-c:v', 'libx264', '-crf', '30',
            '-preset', 'veryfast', '-movflags', '+faststart', str(target)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(frames)


def main():
    OUT.mkdir(exist_ok=True)
    save(logo(), 'company', 'logo.png')

    banners = [
        ('Заботимся о вашем здоровье', 'Приём ведущих специалистов без очередей', (13, 110, 253), (8, 60, 150), (255, 99, 132), 'heart'),
        ('Скидка 15% на первое посещение', 'Промокод WELCOME15 действует до конца месяца', (25, 135, 84), (10, 80, 60), (255, 193, 7), 'plain'),
        ('Современная диагностика', 'МРТ, УЗИ, ЭКГ и анализы в одном месте', (111, 66, 193), (50, 30, 120), (32, 201, 151), 'plain'),
    ]
    for i, b in enumerate(banners, 1):
        save(banner(*b), 'banners', f'banner{i}.jpg', quality=88)

    partners = [
        ('МедФарм', (13, 110, 253), 'circle', 'medpharm'),
        ('БелЛаб', (25, 135, 84), 'square', 'bellab'),
        ('ЗдравТех', (220, 53, 69), 'cross', 'zdravtech'),
        ('ФармаЛайн', (111, 66, 193), 'hex', 'pharmaline'),
        ('АкваМед', (13, 160, 200), 'drop', 'aquamed'),
        ('МедДиагноз', (255, 140, 0), 'half', 'diagplus'),
    ]
    for name, color, shape, slug in partners:
        save(partner_logo(name, color, shape), 'partners', f'{slug}.png')

    skin_light, skin_mid, skin_tan = (247, 214, 190), (232, 190, 160), (205, 160, 125)
    people = {
        'doctors/doc_ivanov.png': (skin_mid, (70, 60, 55), 'short', (255, 255, 255), ((190, 215, 245), (140, 180, 235)), False, True),
        'doctors/doc_petrov.png': (skin_light, (45, 40, 40), 'short', (240, 248, 255), ((200, 235, 220), (150, 205, 185)), False, False),
        'doctors/doc_sidorova.png': (skin_light, (120, 70, 40), 'long', (255, 255, 255), ((245, 215, 225), (230, 170, 195)), True, False),
        'doctors/doc_kozlov.png': (skin_tan, (160, 160, 165), 'bald', (240, 248, 255), ((220, 215, 245), (175, 165, 225)), False, True),
        'contacts/smirnov.png': (skin_mid, (150, 150, 155), 'short', (30, 70, 120), ((225, 232, 245), (185, 200, 225)), False, True),
        'contacts/orlova.png': (skin_light, (190, 120, 60), 'bun', (30, 110, 120), ((240, 230, 215), (225, 195, 160)), True, False),
        'contacts/lebedev.png': (skin_tan, (35, 30, 30), 'short', (20, 100, 80), ((215, 240, 225), (165, 215, 185)), False, False),
    }
    for path, args in people.items():
        d, f = path.split('/')
        save(portrait(*args), d, f)

    news = [
        ('Новый кардиоцентр', (13, 110, 253), (8, 50, 130), 'heart', 'cardio.jpg'),
        ('Бесплатное ЭКГ', (25, 135, 84), (10, 80, 60), 'ecg', 'ecg.jpg'),
        ('Вакцинация от гриппа', (111, 66, 193), (50, 30, 120), 'cross', 'vaccine.jpg'),
    ]
    for title, c1, c2, sym, fname in news:
        save(news_image(title, c1, c2, sym), 'news', fname, quality=88)

    make_video()
    print('Готово:', OUT)


if __name__ == '__main__':
    main()
