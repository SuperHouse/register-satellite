from unittest.mock import patch

import pytest
from django.contrib.auth import authenticate, get_user_model
from django.test import RequestFactory

from register_satellite.auth_backends import RegisterAuthBackend
from register_satellite.client import RegisterAPIError
from register_satellite.context_processors import operator_avatar
from register_satellite.models import OperatorProfile

pytestmark = pytest.mark.django_db
PROFILE = {'id': 5, 'email': 'op@example.com', 'full_name': 'Op Erator', 'avatar_type': 'gravatar', 'is_staff': True}
VERIFY = 'register_satellite.client.RegisterClient.verify_operator'
UNREACHABLE = RegisterAPIError('Could not reach Register: timed out')
REJECTED = RegisterAPIError('Invalid email or password', status_code=401)
NOT_STAFF = RegisterAPIError('User is not a staff member', status_code=403)
KEY_REFUSED = RegisterAPIError('refused', status_code=401, device_key_refused=True)
SERVER_ERROR = RegisterAPIError('Server Error', status_code=500)


def login(password='hunter2', username='op@example.com'):
    return RegisterAuthBackend().authenticate(None, username=username, password=password)


@patch(VERIFY, return_value=PROFILE)
def test_success_makes_local_user_and_profile(_):
    user = login()
    assert (user.username, user.email, user.get_full_name(), user.is_staff) == ('op@example.com', 'op@example.com', 'Op Erator', True)
    assert user.check_password('hunter2')
    profile = OperatorProfile.objects.get(user=user)
    assert (profile.register_user_id, profile.full_name, profile.avatar_type) == (5, 'Op Erator', 'gravatar')


@patch(VERIFY, return_value=PROFILE)
def test_success_refreshes_the_cached_password(_):
    login('old-password')
    login('new-password')
    user = get_user_model().objects.get(username='op@example.com')
    assert user.check_password('new-password') and not user.check_password('old-password')


@patch(VERIFY, return_value=PROFILE)
def test_a_second_login_keeps_the_other_logins(_):
    """The same password again must not change the password hash: Django's session auth hash
    comes from it, so a new hash logs out the user's other browsers."""
    first = login()
    hash_before, session_hash_before = first.password, first.get_session_auth_hash()
    second = login()
    assert second.password == hash_before
    assert second.get_session_auth_hash() == session_hash_before


@pytest.mark.parametrize('error', [REJECTED, RegisterAPIError('User is not a staff member', status_code=403)])
def test_rejection_returns_none(error):
    with patch(VERIFY, side_effect=error):
        assert login() is None


def test_rejection_never_falls_back_to_the_cached_password():
    with patch(VERIFY, return_value=PROFILE):
        login()
    with patch(VERIFY, side_effect=REJECTED):
        assert login() is None


@patch(VERIFY, side_effect=UNREACHABLE)
def test_unreachable_without_a_cached_password(_):
    assert login() is None


def test_unreachable_uses_the_cached_password():
    with patch(VERIFY, return_value=PROFILE):
        login()
    with patch(VERIFY, side_effect=UNREACHABLE):
        assert login().username == 'op@example.com'
        assert login('totally-wrong') is None


def test_unreachable_uses_the_latest_password():
    with patch(VERIFY, return_value=PROFILE):
        login('old-password')
        login('new-password')
    with patch(VERIFY, side_effect=UNREACHABLE):
        assert login('old-password') is None
        assert login('new-password') is not None


@patch(VERIFY, return_value=PROFILE)
def test_django_authenticate_uses_the_backend(_):
    assert authenticate(None, username='op@example.com', password='hunter2').username == 'op@example.com'


@pytest.mark.parametrize('error', [REJECTED, NOT_STAFF, KEY_REFUSED])
def test_no_backend_accepts_the_cached_password_after_a_rejection(error):
    """Through Django's authenticate(), so with every backend in AUTHENTICATION_BACKENDS."""
    with patch(VERIFY, return_value=PROFILE):
        login()
    with patch(VERIFY, side_effect=error):
        assert authenticate(None, username='op@example.com', password='hunter2') is None


@pytest.mark.parametrize('error', [UNREACHABLE, SERVER_ERROR, RegisterAPIError('Bad Gateway', status_code=502)])
def test_cached_password_works_when_register_is_unavailable(error):
    with patch(VERIFY, return_value=PROFILE):
        login()
    with patch(VERIFY, side_effect=error):
        assert authenticate(None, username='op@example.com', password='hunter2') is not None
        assert authenticate(None, username='op@example.com', password='totally-wrong') is None


@pytest.mark.parametrize('error', [REJECTED, KEY_REFUSED, UNREACHABLE, SERVER_ERROR])
def test_local_account_works_whatever_register_says(error):
    get_user_model().objects.create_superuser('localadmin', password='local-password')
    with patch(VERIFY, side_effect=error):
        assert authenticate(None, username='localadmin', password='local-password') is not None


@pytest.mark.parametrize('error, text', [
    (REJECTED, None), (NOT_STAFF, None), (KEY_REFUSED, 'API key'), (UNREACHABLE, 'could not reach Register'),
    (SERVER_ERROR, 'HTTP 500')])
def test_login_error_text_for_the_login_page(error, text):
    request = RequestFactory().post('/')
    with patch(VERIFY, side_effect=error):
        assert authenticate(request, username='op@example.com', password='hunter2') is None
    message = getattr(request, 'register_login_error', None)
    assert message is None if text is None else text in message


def test_empty_login_is_not_sent_to_register():
    with patch(VERIFY) as verify:
        assert login(password='') is None
        verify.assert_not_called()


def request_for(user):
    request = RequestFactory().get('/')
    request.user = user
    return request


def test_avatar_gravatar():
    user = get_user_model().objects.create_user(username='op@example.com', email='op@example.com')
    OperatorProfile.objects.create(user=user, register_user_id=5, full_name='Jon Oxer', avatar_type='gravatar')
    ctx = operator_avatar(request_for(user))
    assert ctx['operator_display_name'] == 'Jon Oxer'
    assert 'gravatar.com/avatar' in ctx['operator_avatar_url']


def test_avatar_initials():
    user = get_user_model().objects.create_user(username='op@example.com', email='op@example.com')
    OperatorProfile.objects.create(user=user, register_user_id=5, full_name='Jon Oxer', avatar_type='initials')
    ctx = operator_avatar(request_for(user))
    assert (ctx['operator_avatar_url'], ctx['operator_initials']) == (None, 'JO')
    assert ctx['operator_avatar_color'].startswith('#')


def test_avatar_local_account_without_profile():
    user = get_user_model().objects.create_user(username='localadmin')
    assert operator_avatar(request_for(user))['operator_display_name'] == 'localadmin'


def test_avatar_not_logged_in():
    from django.contrib.auth.models import AnonymousUser
    assert operator_avatar(request_for(AnonymousUser())) == {}
