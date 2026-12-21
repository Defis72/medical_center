from django.db.models import Sum

from .models import CartItem, CompanyInfo


def user_roles(request):
    """Общие данные для всех шаблонов: роли, часовой пояс, логотип компании, размер корзины."""
    context = {
        'is_doctor': False,
        'user_profile': None,
        'user_tz': '',
        'cart_count': 0,
        'company': CompanyInfo.objects.first(),
    }
    if request.user.is_authenticated:
        try:
            profile = request.user.profile
            context['user_profile'] = profile
            context['user_tz'] = profile.user_timezone
        except Exception:
            pass
        try:
            request.user.doctor_profile
            context['is_doctor'] = True
        except Exception:
            pass
        context['cart_count'] = CartItem.objects.filter(user=request.user).aggregate(
            n=Sum('quantity'))['n'] or 0
    return context
