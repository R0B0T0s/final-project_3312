import pytest

from accounts.models import User
from tests.helpers import make_suspended_user, make_user


@pytest.fixture
def student(db):
    return make_user(User.Role.STUDENT)


@pytest.fixture
def other_student(db):
    return make_user(User.Role.STUDENT)


@pytest.fixture
def faculty(db):
    return make_user(User.Role.FACULTY)


@pytest.fixture
def admin_user(db):
    return make_user(User.Role.ADMIN)


@pytest.fixture
def suspended_student(db):
    return make_suspended_user(User.Role.STUDENT)


def _logged_in(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def student_client(client, student):
    return _logged_in(client, student)


@pytest.fixture
def faculty_client(client, faculty):
    return _logged_in(client, faculty)


@pytest.fixture
def admin_client(client, admin_user):
    return _logged_in(client, admin_user)


@pytest.fixture
def suspended_client(client, suspended_student):
    return _logged_in(client, suspended_student)


@pytest.fixture
def media_root(settings, tmp_path):
    """Store uploaded files in a temporary folder for the test."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT
