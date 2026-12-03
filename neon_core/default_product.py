"""Minimal standalone workspace: accounts, audit, help and diagnostics."""
SLUG='neon-core'
TITLE='NEON // Core'
from . import __version__
VERSION=__version__
DESCRIPTION='Shared runtime and design system for NEON products.'
COOKIE_PREFIX='neon_core'
DB_FILENAME='neon-core.sqlite3'
TIMEZONE='UTC'
SCHEMA_VERSION=1
LEGACY_VERSIONS=()
ROLES=('admin','viewer')
TABLES=()
WRITE={r:frozenset() for r in ROLES}
READ={}
PERMISSIONS=[]
DOMAIN_SCHEMA=''
ADAPTER=None
ETL=None
STATIC_ASSETS={}
REQUIRES_CORE_API=1
