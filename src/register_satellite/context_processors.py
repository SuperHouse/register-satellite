# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
from .avatar import get_avatar_color, get_gravatar_url, get_initials
from .models import OperatorProfile


def operator_avatar(request):
    """The operator's name and avatar for the top bar, as Register shows them. A local account
    without an OperatorProfile (for example one made with createsuperuser) uses Django's own
    names. Gives operator_display_name, operator_avatar_url (None for initials),
    operator_initials and operator_avatar_color."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {}
    try:
        profile = user.operator_profile
    except OperatorProfile.DoesNotExist:
        profile = None
    full_name = profile.full_name if profile else user.get_full_name()
    use_gravatar = bool(profile and profile.avatar_type == 'gravatar')
    return {
        'operator_display_name': full_name or user.get_short_name() or user.get_username(),
        'operator_avatar_url': get_gravatar_url(user.email) if use_gravatar else None,
        'operator_initials': get_initials(full_name, user.email),
        'operator_avatar_color': get_avatar_color(user.email),
    }
