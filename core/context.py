from django.conf import settings


def beta(request):
    return {
        "beta_invite_only": settings.BETA_INVITE_ONLY,
        "beta_reset_available": settings.DEBUG or bool(settings.EMAIL_HOST or settings.RESEND_API_KEY),
    }
