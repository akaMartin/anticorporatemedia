import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def make_user(db):
    """Create a user: make_user("ana") -> username ana, display name Ana."""

    def _make(username):
        return get_user_model().objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="x",
            display_name=username.capitalize(),
        )

    return _make
