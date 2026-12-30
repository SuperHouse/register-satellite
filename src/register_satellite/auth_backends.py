# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
"""Operator login through Register, with a locally cached password hash, so that the device
keeps working when Register cannot be reached. Register decides whenever it can be reached: when
it rejects a login (wrong password, or not staff), the cached password is never used. Only when
Register did not check the login (RegisterAPIError.register_unavailable: it cannot be reached, or
it has an error of its own, 5xx) is the local password checked.

Use both backends. Django tries the next one after a rejection, so with Django's own ModelBackend
in second place, the cached password is accepted after Register has rejected the login.

    AUTHENTICATION_BACKENDS = [
        'register_satellite.auth_backends.RegisterAuthBackend',
        'register_satellite.auth_backends.LocalAccountBackend',
    ]

When a login fails for a reason that is not the operator's fault, the backend sets
request.register_login_error to a text that the login page can show.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .client import RegisterAPIError, RegisterClient
from .models import OperatorProfile

KEY_REFUSED_MESSAGE = (
    "Register refused this device's API key, so your login could not be checked. Your email and password "
    "may be correct. Ask an administrator to check the device's API key and that Register allows its IP address."
)
REGISTER_ERROR_MESSAGE = (
    'Register had an error (HTTP {status_code}), so it could not check your login. Until this is fixed, you can '
    'log in only if you have logged in on this device before, with the password that you used then.'
)
UNREACHABLE_MESSAGE = (
    'This device could not reach Register. Until it can, you can log in only if you have logged in on this '
    'device before, with the password that you used then.'
)


class RegisterAuthBackend(ModelBackend):
    """Only authenticate() is different from ModelBackend: get_user() and the permission checks
    are its own."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        try:
            profile_data = RegisterClient.from_settings().verify_operator(username, password)
        except RegisterAPIError as exc:
            self._set_login_error(request, exc)
            if exc.register_unavailable:
                return self._authenticate_locally(username, password)
            return None     # Register rejected the login: never fall back to the local password
        return self._sync_local_user(username, profile_data, password)

    @staticmethod
    def _set_login_error(request, exc):
        """The login page shows this only if the login fails, so it does no harm when the cached
        password or a local account is then accepted."""
        if request is None:
            return
        if exc.device_key_refused:
            request.register_login_error = KEY_REFUSED_MESSAGE
        elif exc.status_code is None:
            request.register_login_error = UNREACHABLE_MESSAGE
        elif exc.status_code not in (401, 403):
            request.register_login_error = REGISTER_ERROR_MESSAGE.format(status_code=exc.status_code)

    def _sync_local_user(self, email, profile_data, password):
        """Makes the local user match Register, including the cached password hash, so that the
        local fallback works after a password change in Register."""
        user, _ = get_user_model().objects.get_or_create(username=email)
        user.email = email
        user.first_name = profile_data.get('full_name') or ''   # for user.get_full_name()
        user.is_staff = True        # Register refuses a user who is not staff
        # Only when the password has changed: set_password() makes a new hash (a new salt) even
        # for the same password, and Django's session auth hash comes from the password hash,
        # so every other login of this user (another browser, the device's kiosk) was logged
        # out at its next request (OpenTorch, 2026-12-28).
        if not user.check_password(password):
            user.set_password(password)
        user.save()
        OperatorProfile.objects.update_or_create(
            user=user,
            defaults={
                'register_user_id': profile_data['id'],
                'full_name': profile_data.get('full_name') or '',
                'avatar_type': profile_data.get('avatar_type') or '',
            },
        )
        return user

    def _authenticate_locally(self, email, password):
        try:
            user = get_user_model().objects.get(username=email)
        except get_user_model().DoesNotExist:
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


class LocalAccountBackend(ModelBackend):
    """Django's own password login, but only for accounts that did not come from Register (made
    with createsuperuser). An account with an OperatorProfile has a cached password hash, which
    only RegisterAuthBackend may use."""

    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and not OperatorProfile.objects.filter(user=user).exists()
