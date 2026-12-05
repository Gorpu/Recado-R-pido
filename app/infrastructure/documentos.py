"""Upload isolado com liberação explícita dos recursos."""
from pathlib import Path
from tempfile import TemporaryDirectory

from werkzeug.utils import secure_filename


def arquivo_unico(files):
    if len(files) != 1 or not files[0].filename:
        raise ValueError('Envie exatamente um arquivo no campo file.')
    name = secure_filename(files[0].filename)
    if not name:
        raise ValueError('Nome de arquivo inválido.')
    return files[0], name


def salvar(upload, path):
    upload.save(path)
    if not path.stat().st_size:
        raise ValueError('Arquivo vazio.')
    return str(path)


def preparar_documento(files):
    upload, name = arquivo_unico(files)
    temporary = TemporaryDirectory(prefix='recado_rapido_upload_')
    try:
        path = salvar(upload, Path(temporary.name) / name)
        return path, temporary.cleanup
    except Exception:
        temporary.cleanup()
        raise
