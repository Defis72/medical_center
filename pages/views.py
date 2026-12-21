from django.shortcuts import render, get_object_or_404
from clinic.models import NewsArticle, Glossary, Vacancy, CompanyInfo, Contact


def about(request):
    company = CompanyInfo.objects.first()
    return render(request, 'pages/about.html', {'company': company})


def news(request):
    articles = NewsArticle.objects.filter(is_active=True)
    return render(request, 'pages/news.html', {'articles': articles})


def news_detail(request, pk):
    article = get_object_or_404(NewsArticle, pk=pk, is_active=True)
    return render(request, 'pages/news_detail.html', {'article': article})


def glossary(request):
    terms = Glossary.objects.all()
    return render(request, 'pages/glossary.html', {'terms': terms})


def contacts(request):
    company = CompanyInfo.objects.first()
    contacts_list = Contact.objects.all().select_related('department')
    return render(request, 'pages/contacts.html', {
        'company': company,
        'contacts': contacts_list,
    })


def privacy(request):
    return render(request, 'pages/privacy.html')


def vacancies(request):
    vacs = Vacancy.objects.filter(is_active=True)
    return render(request, 'pages/vacancies.html', {'vacancies': vacs})
