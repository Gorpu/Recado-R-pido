import yaml
import os
import json
import sys
from pathlib import Path
from typing import Any
from ..runtime_paths import config_path

class ReadConfig:

    @staticmethod
    def yaml_to_dict() -> dict[str, Any] | None:
        try:
            with open(config_path("config.yaml"), "r", encoding="utf-8") as file:
                settings = yaml.safe_load(file) or {}
                if not isinstance(settings, dict):
                    raise ValueError('config.yaml deve conter um mapa de configuracoes.')
                return settings
        except FileNotFoundError:
            return {}
        except (OSError, yaml.YAMLError) as error:
            raise ValueError(f'Erro ao ler config.yaml: {error}') from error

    @staticmethod
    def chrome_options(settings=None):
        """Resolve caminhos relativos a pasta do config, inclusive no executavel."""
        settings = ReadConfig.yaml_to_dict() if settings is None else settings

        def path_value(key):
            value = settings.get(key)
            if isinstance(value, dict):
                platform_name = 'windows' if sys.platform.startswith('win') else 'linux'
                value = value.get(platform_name, value.get('path'))
            if isinstance(value, dict):
                value = value.get('path')
            if value is None:
                return None
            if not isinstance(value, str):
                raise ValueError(f'{key} deve ser um caminho em texto ou um mapa por sistema no config.yaml.')
            if not value.strip():
                return None
            path = Path(os.path.expandvars(value.strip())).expanduser()
            return path if path.is_absolute() else config_path('config.yaml').parent / path

        chrome = path_value('chrome_path')
        configured_data_dir = path_value('chrome_user_data_dir')
        if chrome is None:
            base = config_path('config.yaml').parent / 'home' / 'whatsapp_session'
            executable = None
        else:
            if not chrome.exists():
                raise ValueError(f'chrome_path nao encontrado: {chrome}')
            base = chrome.parent if chrome.is_file() else chrome
            executable = chrome if chrome.is_file() else next((candidate for candidate in (
                base / 'chrome.exe', base / 'Application' / 'chrome.exe',
                base / 'App' / 'Chrome-bin' / 'chrome.exe',
            ) if candidate.is_file()), None)

        # Instalacoes padrao nao sao pastas gravaveis para a sessao do ERP.
        if chrome is not None:
            installation_roots = [
                Path(root) / 'Google' / 'Chrome'
                for key in ('ProgramFiles', 'ProgramFiles(x86)', 'ProgramW6432', 'LOCALAPPDATA')
                if (root := os.environ.get(key))
            ]
            if any(base.resolve() in (root.resolve(), (root / 'Application').resolve())
                   for root in installation_roots):
                base = config_path('config.yaml').parent / 'home' / 'whatsapp_session'
                chrome = None

        # Perfis do Chrome precisam de links simbolicos; em volumes exFAT,
        # configure chrome_user_data_dir em um filesystem Linux nativo.
        if configured_data_dir is not None:
            data_dir = configured_data_dir
        else:
            # Chrome portatil preserva seus dados; instalado usa a sessao do ERP.
            candidates = [base / name for name in ('User Data', 'user_data', 'Data/profile', 'profile')]
            data_dir = next((candidate for candidate in [base, *candidates]
                             if (candidate / 'Local State').is_file()), None)
            if data_dir is None:
                data_dir = next((candidate for candidate in [base, *candidates]
                                 if (candidate / 'Default').is_dir()
                                 or any(candidate.glob('Profile *'))), None)
            if data_dir is None:
                data_dir = base if chrome is None else base / 'User Data'

        directory = 'Default'
        state_file = data_dir / 'Local State'
        if state_file.is_file():
            try:
                state = json.loads(state_file.read_text(encoding='utf-8'))
                directory = state.get('profile', {}).get('last_used') or 'Default'
            except (OSError, ValueError, AttributeError) as error:
                raise ValueError(f'Nao foi possivel ler o perfil do Chrome: {state_file}') from error
        elif not (data_dir / 'Default').is_dir():
            profiles = sorted(path.name for path in data_dir.glob('Profile *') if path.is_dir())
            if len(profiles) > 1:
                raise ValueError('Mais de um perfil encontrado sem Local State para identificar o ultimo usado.')
            if profiles:
                directory = profiles[0]
        if not isinstance(directory, str) or directory in ('.', '..') or '/' in directory or '\\' in directory:
            raise ValueError('Nome de perfil invalido no Local State do Chrome.')
        options = {'user_data_dir': str(data_dir), 'args': [f'--profile-directory={directory}']}
        if executable is not None:
            options['executable_path'] = str(executable)
        else:
            options['channel'] = 'chrome'
        return options
