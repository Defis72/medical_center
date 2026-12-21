"""Делает версию сайта БЕЗ Bootstrap (для отдельной ветки на GitHub).

Использование (из корня проекта):  python tools/strip_bootstrap.py
Удаляет подключения Bootstrap CSS/JS и Bootstrap Icons из templates/base.html.
"""
import pathlib
import re

path = pathlib.Path(__file__).resolve().parent.parent / 'templates' / 'base.html'
html = path.read_text(encoding='utf-8')
html = re.sub(r'\s*<link[^>]*bootstrap[^>]*>', '', html)
html = re.sub(r'\s*<script[^>]*bootstrap[^>]*></script>', '', html)
path.write_text(html, encoding='utf-8')
print('Bootstrap удалён из', path)
