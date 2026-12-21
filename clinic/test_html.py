"""Тесты вёрстки: мета-данные, иконка, семантика, страница-справочник, генератор текста."""
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from clinic import lorem


class MetaAndSemanticsTests(TestCase):
    def test_head_metadata_and_icon(self):
        html = self.client.get(reverse('clinic:home')).content.decode()
        for fragment in ['<meta name="description"', '<meta name="keywords"', '<meta name="robots"',
                         'rel="canonical"', 'rel="icon"', 'apple-touch-icon', 'property="og:title"',
                         'application/ld+json', 'MedicalClinic', 'lang="ru"']:
            self.assertIn(fragment, html)

    def test_semantic_landmarks(self):
        html = self.client.get(reverse('clinic:home')).content.decode()
        for tag in ['<header>', '<main ', '<footer', '<nav ', '<address>', '<time ']:
            self.assertIn(tag, html)

    def test_page_specific_description(self):
        from clinic.models import NewsArticle
        article = NewsArticle.objects.create(title='Заголовок', summary='Краткое описание статьи',
                                             content='Полный текст', is_active=True)
        html = self.client.get(reverse('pages:news_detail', args=[article.pk])).content.decode()
        self.assertIn('content="Краткое описание статьи"', html)
        self.assertIn('<article>', html)

    def test_static_assets_exist(self):
        for name in ['img/favicon.ico', 'img/favicon.svg', 'img/apple-touch-icon.png', 'img/og-image.png',
                     'demo/pamyatka.pdf', 'demo/melody.mp3', 'demo/melody.ogg', 'demo/promo.mp4',
                     'demo/promo.ru.vtt', 'demo/hero-480.jpg', 'demo/hero-800.webp']:
            self.assertTrue(Path(settings.BASE_DIR, 'static', name).exists(), name)


class HtmlDemoPageTests(TestCase):
    def test_contains_required_elements(self):
        html = self.client.get(reverse('clinic:html_demo')).content.decode()
        for fragment in ['<pre><code>', '<abbr ', '<dfn', '<blockquote', '<q ', '<time ', '<wbr>', '<br>',
                         'download', 'href="#', '<figure', '<picture>', 'srcset=', '<dl', '<ol ', '<table',
                         '<caption>', 'colspan=', 'rowspan=', 'headers=', '<iframe', '<audio', '<video',
                         '<track', '<select', '<optgroup', '<datalist', '<textarea', '<fieldset',
                         'type="email"', 'type="date"', 'type="range"', 'type="color"', 'type="file"',
                         'type="radio"', 'type="checkbox"', 'type="number"', 'type="tel"', 'type="url"',
                         'pattern=', 'required', 'minlength', 'tabindex', 'contenteditable', 'data-']:
            self.assertIn(fragment, html, fragment)

    def test_form_echo(self):
        r = self.client.get(reverse('clinic:html_demo'), {'demo_form': '1', 'name': 'Иван'})
        self.assertContains(r, 'Форма прошла проверку')
        self.assertEqual(r.context['submitted'], [('name', 'Иван')])

    def test_adult_limit_is_18_years(self):
        r = self.client.get(reverse('clinic:html_demo'))
        self.assertEqual(r.context['today'].year - r.context['adult_limit'].year, 18)


class LoremTests(TestCase):
    def test_deterministic_and_nonempty(self):
        self.assertEqual(lorem.paragraph(5), lorem.paragraph(5))
        self.assertNotEqual(lorem.paragraph(5), lorem.paragraph(6))
        self.assertTrue(lorem.title(1)[0].isupper())
        self.assertEqual(len(lorem.paragraphs(3)), 3)
