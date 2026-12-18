# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
"""Client for Register's API (Register's API.md), as used by a satellite device: a tester, a
reflow oven, a photo box. The device calls Register with its own API key (X-API-Key).

This module does not need Django. RegisterClient.from_settings() reads REGISTER_API_URL and
REGISTER_API_KEY from Django settings, for a device whose UI is a Django app.

Calls for one kind of device (test suites, reflow settings, photo uploads) stay in that
device's own project, on top of get() and post()."""
import requests

REQUEST_TIMEOUT_SECONDS = 10


class RegisterAPIError(Exception):
    """Any failure to talk to Register. status_code is None when Register could not be reached
    (a network error, a timeout, or settings that are not configured), and the HTTP status when
    Register answered with an error. RegisterAuthBackend depends on this difference: it falls
    back to the local password only when Register could not be reached."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RegisterClient:
    def __init__(self, base_url, api_key, timeout=REQUEST_TIMEOUT_SECONDS):
        self.base_url = (base_url or '').rstrip('/')
        self.api_key = api_key or ''
        self.timeout = timeout

    @classmethod
    def from_settings(cls):
        """A client from Django settings REGISTER_API_URL and REGISTER_API_KEY. Settings that
        are missing or empty give an error at the first call, not here."""
        from django.conf import settings
        return cls(getattr(settings, 'REGISTER_API_URL', ''), getattr(settings, 'REGISTER_API_KEY', ''))

    def get(self, path, params=None):
        """GET api/v1/<path>. Returns the requests.Response."""
        return self._request(requests.get, path, params=params)

    def post(self, path, json=None, data=None, files=None):
        """POST api/v1/<path>, with a JSON body, or with form data and files (multipart).
        Returns the requests.Response."""
        kwargs = {'json': json} if files is None and data is None else {'data': data, 'files': files}
        return self._request(requests.post, path, **kwargs)

    def verify_operator(self, email, password):
        """Checks an operator's Register login with POST auth/verify/, called as this device.
        Returns the operator's profile (id, email, full_name, avatar_type, is_staff).
        RegisterAPIError with status_code 401: wrong email or password. 403: not staff."""
        return self.post('auth/verify/', json={'email': email, 'password': password}).json()

    def _request(self, method, path, **kwargs):
        if not self.base_url or not self.api_key:
            raise RegisterAPIError('REGISTER_API_URL and REGISTER_API_KEY must both be configured')
        try:
            response = method(f'{self.base_url}/api/v1/{path}', headers={'X-API-Key': self.api_key},
                              timeout=self.timeout, **kwargs)
        except requests.RequestException as exc:
            raise RegisterAPIError(f'Could not reach Register: {exc}') from exc
        if not 200 <= response.status_code < 300:
            message = response.text
            try:
                message = response.json().get('message', message)
            except (ValueError, AttributeError):
                pass
            raise RegisterAPIError(message, status_code=response.status_code)
        return response
