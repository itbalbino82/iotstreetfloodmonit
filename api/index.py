"""Ponto de entrada do Vercel: expõe a aplicação ASGI (API + páginas web) como função serverless."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from webapp.main import app  # noqa: E402,F401
