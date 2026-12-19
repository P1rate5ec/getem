"""Local web UI assets (templates/ and static/) and the nav/facet registry.

Nothing in here talks to the store or the pipeline. The pages get every piece of
data from the loopback JSON API in getem/api.py, which calls getem.service.
"""

from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"
