from django.shortcuts import render


def home(request):
    """Placeholder home page until the feed is built."""
    return render(request, "home.html")
