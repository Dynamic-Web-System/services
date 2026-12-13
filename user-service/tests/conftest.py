from __future__ import annotations

import os


os.environ.setdefault('KEYCLOAK_URL', 'https://keycloak.example.test/auth')
os.environ.setdefault('KEYCLOAK_REALM', 'test-realm')
os.environ.setdefault('KEYCLOAK_ADMIN_CLIENT_ID', 'user-service-admin')
os.environ.setdefault('METRICS_PORT', '0')  # Any free port
