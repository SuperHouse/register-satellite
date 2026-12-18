# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
from django.apps import AppConfig


class RegisterSatelliteConfig(AppConfig):
    name = 'register_satellite'
    verbose_name = 'Register satellite'
    default_auto_field = 'django.db.models.BigAutoField'
