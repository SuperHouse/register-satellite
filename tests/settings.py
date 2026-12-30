SECRET_KEY = 'tests-only'
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'register_satellite']
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
AUTHENTICATION_BACKENDS = [
    'register_satellite.auth_backends.RegisterAuthBackend',
    'register_satellite.auth_backends.LocalAccountBackend',
]
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']     # fast, tests only
REGISTER_API_URL = 'https://register.example.com'
REGISTER_API_KEY = 'test-key'
USE_TZ = True
