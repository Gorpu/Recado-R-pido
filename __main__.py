"""Entrada do serviço; a implementação fica no pacote app."""
if __package__:
    from .app.__main__ import main
else:
    from app.__main__ import main


if __name__ == '__main__':
    main()
