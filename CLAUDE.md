# CLAUDE.md

Guidance for Claude Code in `register-satellite`. Read the `CLAUDE.md` of the folder above first
(`~/Dropbox/src/Testomatic-projects`), and [README.md](README.md) for what the package does.

## What this is

The code that every Register satellite device shares: the Register API client, and a Django app
for operator login through Register (offline fallback), `OperatorProfile` and the operator's
avatar. Made on 2026-12-18 from testomatic-ui's `core` code, when OpenTorch became the second
satellite; PhotoBox will be the third. Jon decided to break it out then, and not to copy it again.

## Rules

- **Only code that every satellite needs goes here.** A call that one kind of device makes (test
  suites, reflow settings, a photo upload) stays in that device's project, on top of
  `RegisterClient.get()` and `post()`. Before you add something general, such as an upload queue
  with retries, check that two devices need it in the same form.
- **The login rule is security code.** Register decides whenever it can be reached. The local
  password hash is used only when Register did not check the login
  (`RegisterAPIError.register_unavailable`: not reachable, or a 5xx; Jon, 2026-12-30), never after
  Register rejects a login. This needs `LocalAccountBackend` as the second backend, not Django's
  `ModelBackend`. `tests/test_auth.py` holds this rule, through `authenticate()`; keep those tests.
- **Devices install it from a git tag** (README, "Release"). A change reaches a device only after a
  new tag and a change of the tag in that device's `requirements.txt`.
- **The model is in use on devices.** A change to `OperatorProfile` needs a migration, and the
  migrations must work on Django 5.2 (testomatic-ui) as well as the newest Django.
- Do not commit or push: Jon makes all commits.

## State (2026-12-18)

- Version 0.1.0. Not a git repository yet, and no GitHub remote yet (Jon makes them).
- Users: OpenTorch's UI (`ui/`, Phase 4, not started). testomatic-ui still has its own copy; to
  move it here, its `core.OperatorProfile` rows must move to this app without loss.
- Tests: 29, with Python 3.14 + Django 6.1 and with Python 3.12 + Django 5.2.

## Commands

```sh
venv/bin/python -m pytest                     # tests
cd src && DJANGO_SETTINGS_MODULE=tests.settings PYTHONPATH=..:. \
  ../venv/bin/python -m django makemigrations register_satellite    # after a model change
```
