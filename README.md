# register-satellite

Shared code for the satellite devices of SuperHouse Register: the Testomatic tester, the
OpenTorch reflow oven, the PhotoBox, and the devices that come after them. Each device calls
Register's API with its own API key, and its operators log in with their Register accounts.

The package has two parts:

- **`register_satellite.client`:** the Register API client. It needs only `requests`, not Django.
- **The `register_satellite` Django app:** operator login through Register, with an offline
  fallback, the cached `OperatorProfile`, and the operator's avatar for the top bar.

Calls for one kind of device (test suites, reflow settings, photo uploads) stay in that device's
own project, on top of `RegisterClient.get()` and `post()`.

## Install

From a tag on GitHub:

```sh
pip install "register-satellite[django] @ git+https://github.com/SuperHouse/register-satellite@v0.1.2"
```

In `requirements.txt`:

```text
register-satellite[django] @ git+https://github.com/SuperHouse/register-satellite@v0.1.2
```

Leave out `[django]` if you use only the client.

## The client

```python
from register_satellite.client import RegisterAPIError, RegisterClient

client = RegisterClient('https://register.example.com', 'device-api-key')
oven = client.get('reflow/oven/').json()
client.post('reflow/sessions/', data={'data': json_text}, files={'log_file': open(path, 'rb')})
```

- `get(path, params=None)` and `post(path, json=None, data=None, files=None)` call
  `<base_url>/api/v1/<path>` with the header `X-API-Key`, and return the `requests.Response`.
  Give `json` for a JSON body, or `data` and `files` for a multipart upload.
- Every 2xx status is a success. Any other status raises `RegisterAPIError` with
  `status_code` and Register's `message`.
- When Register cannot be reached (a network error, a timeout, or no URL or key),
  `RegisterAPIError.status_code` is `None`. `register_unavailable` is `True` then, and for a 5xx.
  `device_key_refused` is `True` when Register refused the device's own API key. No request is sent without a URL and a key.
- `verify_operator(email, password)` checks an operator's login (`POST auth/verify/`) and
  returns the operator's profile. 401: wrong email or password. 403: not staff.
- In a Django project, `RegisterClient.from_settings()` reads `REGISTER_API_URL` and
  `REGISTER_API_KEY` from the settings.

## The Django app

In `settings.py`:

```python
INSTALLED_APPS = [
    ...
    'register_satellite',
]

AUTHENTICATION_BACKENDS = [
    'register_satellite.auth_backends.RegisterAuthBackend',
    'register_satellite.auth_backends.LocalAccountBackend',     # not Django's ModelBackend, see below
]

TEMPLATES[0]['OPTIONS']['context_processors'] += [
    'register_satellite.context_processors.operator_avatar',
]

REGISTER_API_URL = os.environ.get('REGISTER_API_URL', '')
REGISTER_API_KEY = os.environ.get('REGISTER_API_KEY', '')
```

Then run `python manage.py migrate`.

- **Login:** `RegisterAuthBackend` sends the operator's email and password to Register. When
  Register accepts them, the backend makes or updates the local user (staff, with the full name)
  and its `OperatorProfile`, and keeps a hash of the password. When Register rejects them, the
  login fails. When Register cannot be reached, or has an error of its own (5xx), the backend checks the password against the
  hash from the last login through Register. So an operator who logged in once can log in
  offline, and a changed password works offline after the next login through Register.
- **Local accounts:** `LocalAccountBackend` accepts accounts made with `createsuperuser`, with or
  without Register. Do not use Django's `ModelBackend` in its place: Django tries the next backend
  after a rejection, and `ModelBackend` accepts the cached password. Do not give a local account
  the email of a Register user: after one login through Register it is a Register account.
- **Login error text:** when Register refused the device's API key, had an error, or could not be
  reached, the backend sets `request.register_login_error`. Show it on the login page in place of
  "wrong password".
- **`OperatorProfile`:** `user` (`user.operator_profile`), `register_user_id`, `full_name`,
  `avatar_type` and `synced_dt`. Use `register_user_id` to name the operator in the records
  that the device uploads.
- **`operator_avatar` context processor:** gives `operator_display_name`, `operator_avatar_url`
  (a Gravatar URL, or `None`), `operator_initials` and `operator_avatar_color`, so that the top
  bar shows the operator as Register does. A local account without a profile (for example one
  made with `createsuperuser`) shows its Django name.

## Develop

```sh
python3 -m venv venv
xattr -w com.dropbox.ignored 1 venv
venv/bin/pip install -e ".[dev]"
venv/bin/python -m pytest
```

The `xattr` line keeps the venv out of Dropbox (see the `CLAUDE.md` of the folder above).

## Release

1. Change `version` in `pyproject.toml` and `__version__` in
   `src/register_satellite/__init__.py`.
2. Commit, and tag the commit `v<version>`. Push the tag.
3. Change the tag in each device's `requirements.txt`.

## History

Version 0.1.2 (2026-12-30): **security fix.** A login that Register rejected was accepted with the
cached password, because Django tried `ModelBackend` next. **Each device must change its
`AUTHENTICATION_BACKENDS`** to use `LocalAccountBackend`; the new version alone does not fix it.
Also, a 5xx from Register now counts as "cannot be reached", so operators can log in with the
cached password, and `request.register_login_error` tells the login page why a login failed.

Version 0.1.1 (2026-12-28): a login no longer logs out the user's other browsers. The
backend set the cached password at every login, and `set_password()` makes a new hash even for
the same password; Django's session auth hash comes from the password hash, so every other
session of the user ended (found on OpenTorch: the kiosk and a computer logged each other out).
Now the password is set only when it has changed.

Version 0.1.0 (2026-12-18) is the Register code of testomatic-ui (`core/register_client.py`,
`core/auth_backends.py`, `OperatorProfile`, `core/avatar.py` and the `operator_avatar` context
processor), moved here when OpenTorch became the second satellite. Differences from that code:

- `RegisterClient` is a class, and it does not need Django.
- Every 2xx status is a success. Before, only 200 was, and uploads answer 201.
- `post()` can send a multipart upload.
- The tester's own calls (test suites, designs, design assets) stayed in testomatic-ui.

testomatic-ui still has its own copy. To move it to this package, its `OperatorProfile` rows must
move to the `register_satellite` app without loss.
