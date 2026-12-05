"""Resolução dos arquivos de configuração fora e dentro do executável."""
from pathlib import Path
import sys


def config_path(name: str) -> Path:
    """Resolve arquivos junto ao executável ou ao diretório de execução."""
    root = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path.cwd()
    return root / name