# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
from django.conf import settings
from django.db import models


class OperatorProfile(models.Model):
    """Links a local user to the Register user it was made from, so that the device's records
    (test runs, reflow sessions, photos) can name the Register user. RegisterAuthBackend updates
    full_name and avatar_type at each login through Register. They can be out of date after a
    time offline: that is the cost of offline login."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='operator_profile')
    register_user_id = models.PositiveIntegerField(unique=True)
    full_name = models.CharField(max_length=200, blank=True)
    avatar_type = models.CharField(max_length=20, blank=True)
    synced_dt = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name or self.user.email or self.user.username
