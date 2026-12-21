import datetime

from django.test import TestCase
from django.urls import reverse

from clinic.models import NewsArticle, Glossary, Vacancy, CompanyInfo, Contact


class PagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.article = NewsArticle.objects.create(
            title='Новая клиника', summary='Открылась новая клиника.', content='Полный текст статьи.')
        cls.hidden = NewsArticle.objects.create(title='Скрытая', content='x', is_active=False)
        Glossary.objects.create(term='Анамнез', definition='История болезни.',
                                created_at=datetime.date(2026, 3, 5))
        Vacancy.objects.create(title='Терапевт', description='Приём пациентов')
        Vacancy.objects.create(title='Закрытая', description='-', is_active=False)
        CompanyInfo.objects.create(
            name='МЦ Тест', address='Минск', phone='+375 (17) 111-11-11', email='a@b.by',
            working_hours='9-18', history='2005 — основание\n\n2010 — расширение\nбез года',
            requisites='УНП 1', video_url='https://example.com/v')
        Contact.objects.create(name='Петров П.П.', position='Врач', description='Ведёт приём',
                               phone='+375 (29) 000-00-00', email='p@b.by')

    def test_all_pages_ok(self):
        for name in ('about', 'news', 'glossary', 'contacts', 'privacy', 'vacancies'):
            self.assertEqual(self.client.get(reverse(f'pages:{name}')).status_code, 200, name)

    def test_news_list_has_summary_and_read_more(self):
        resp = self.client.get(reverse('pages:news'))
        self.assertContains(resp, 'Открылась новая клиника.')
        self.assertContains(resp, 'Читать далее')
        self.assertNotContains(resp, 'Скрытая')

    def test_news_detail_regex_url(self):
        url = reverse('pages:news_detail', kwargs={'pk': self.article.pk})
        self.assertEqual(url, f'/pages/news/{self.article.pk}/')
        self.assertContains(self.client.get(url), 'Полный текст статьи.')
        self.assertEqual(self.client.get(f'/pages/news/{self.hidden.pk}/').status_code, 404)
        self.assertEqual(self.client.get('/pages/news/abc/').status_code, 404)

    def test_glossary_shows_date_added_ddmmyyyy(self):
        self.assertContains(self.client.get(reverse('pages:glossary')), '05/03/2026')

    def test_about_company_details(self):
        resp = self.client.get(reverse('pages:about'))
        self.assertContains(resp, 'История по годам')
        self.assertContains(resp, 'основание')
        self.assertContains(resp, 'Реквизиты')
        self.assertContains(resp, 'без года')

    def test_about_without_company(self):
        CompanyInfo.objects.all().delete()
        self.assertContains(self.client.get(reverse('pages:about')), 'пока не добавлена')

    def test_contacts_employees(self):
        resp = self.client.get(reverse('pages:contacts'))
        self.assertContains(resp, 'Петров П.П.')
        self.assertContains(resp, 'Ведёт приём')

    def test_vacancies_only_active(self):
        resp = self.client.get(reverse('pages:vacancies'))
        self.assertContains(resp, 'Терапевт')
        self.assertNotContains(resp, 'Закрытая')

    def test_history_items_parser(self):
        company = CompanyInfo.objects.first()
        self.assertEqual(company.history_items(),
                         [('2005', 'основание'), ('2010', 'расширение'), ('', 'без года')])
