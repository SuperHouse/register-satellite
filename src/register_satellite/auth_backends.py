# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
"""Operator login through Register, with a locally cached password hash, so that the device
keeps working when Register cannot be reached. Register decides whenever it can be reached: when
it rejects a login (wrong password, or not staff), the cached password is never used. Only when
Register cannot be reached at all (RegisterAPIError.status_code is None) is the local password
checked.

    AUTHENTICATION_BACKENDS = [
        'register_satellite.auth_backends.RegisterAuthBackend',
        'django.contrib.auth.backends.ModelBackend',
    ]
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .client import RegisterAPIError, RegisterClient
from .models import OperatorProfile


class RegisterAuthBackend(ModelBackend):
    """Only authenticate() is different from ModelBackend: get_user() and the permission checks
    are its own."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        try:
            profile_data = RegisterClient.from_settings().verify_operator(username, password)
        except RegisterAPIError as exc:
            if exc.status_code is None:
                return self._authenticate_locally(username, password)
            return None     # Register rejected the login: never fall back to the local password
        return self._sync_local_user(username, profile_data, password)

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
