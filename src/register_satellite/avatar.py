# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
"""The operator's avatar, as Register draws it (Register's device/templatetags/avatar_tags.py):
a Gravatar image if OperatorProfile.avatar_type says so, else the initials on a colour made
from the email address."""
import hashlib


def get_initials(full_name, email):
    if full_name:
        parts = full_name.strip().split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        if len(parts) == 1:
            return parts[0][0].upper()
    if email:
        return email[0].upper()
    return '?'


def get_avatar_color(email):
    if not email:
        return '#6c757d'
    hash_hex = hashlib.md5(email.encode()).hexdigest()
    r, g, b = int(hash_hex[0:2], 16), int(hash_hex[2:4], 16), int(hash_hex[4:6], 16)
    # A colour that is too light is made darker, so that the white initials can be read on it.
    if (r + g + b) / 3 > 200:
        r, g, b = int(r * 0.7), int(g * 0.7), int(b * 0.7)
    return f'#{r:02x}{g:02x}{b:02x}'


def get_gravatar_url(email, size=40):
    if not email:
        return None
    email_hash = hashlib.md5(email.lower().strip().encode()).hexdigest()
    return f'https://www.gravatar.com/avatar/{email_hash}?s={size}&d=identicon'
