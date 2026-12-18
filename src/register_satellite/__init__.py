# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 SuperHouse Automation Pty Ltd <info@superhouse.tv>
"""Shared code for SuperHouse Register satellite devices. `client` needs only requests. The
rest is a Django app ("register_satellite" in INSTALLED_APPS): operator login through Register,
the cached OperatorProfile, and the operator's avatar for the top bar."""
__version__ = '0.1.0'
