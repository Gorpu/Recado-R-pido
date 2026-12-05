"""Regras transacionais entre entidades persistidas pelo ERP."""


class BoletoUseCase:
    def __init__(self, database, boletos, fornecedores):
        self.database, self.boletos, self.fornecedores = database, boletos, fornecedores

    def find_all(self):
        return self.boletos.find_all()

    def find_by_id(self, identifier):
        return self.boletos.find_by_id(identifier)

    def create(self, entity):
        with self.database.transaction() as connection:
            self._validar_fornecedor(entity.id_entidade, connection)
            return self.boletos.create(entity, connection)

    def update(self, identifier, entity):
        with self.database.transaction() as connection:
            self._validar_fornecedor(entity.id_entidade, connection)
            return self.boletos.update(identifier, entity, connection)

    def delete(self, identifier):
        return self.boletos.delete(identifier)

    def _validar_fornecedor(self, identifier, connection):
        if self.fornecedores.find_by_id(identifier, connection) is None:
            raise LookupError('Fornecedor do boleto não encontrado.')


class MensagemUseCase:
    def __init__(self, database, mensagens):
        self.database, self.mensagens = database, mensagens

    def find_all(self):
        return self.mensagens.find_all()

    def find_by_id(self, identifier):
        return self.mensagens.find_by_id(identifier)

    def create(self, entity):
        self._validar_tipo(entity.tipo_mensagem)
        return self.mensagens.create(entity)

    def update(self, identifier, entity):
        with self.database.transaction() as connection:
            current = self.mensagens.find_by_id(identifier, connection)
            if current is None:
                raise LookupError('Mensagem não encontrada.')
            if current.tipo_mensagem != entity.tipo_mensagem and self._esta_vinculada(identifier, connection):
                raise ValueError('Não altere o tipo de uma mensagem vinculada a entidades.')
            return self.mensagens.update(identifier, entity, connection)

    def delete(self, identifier):
        with self.database.transaction() as connection:
            if self._esta_vinculada(identifier, connection):
                raise ValueError('A mensagem está vinculada a entidades e não pode ser excluída.')
            return self.mensagens.delete(identifier, connection)

    def _esta_vinculada(self, identifier, connection):
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1 FROM notificacao_entidade WHERE mensagem_id=%s LIMIT 1', (identifier,))
            return cursor.fetchone() is not None

    @staticmethod
    def _validar_tipo(value):
        if value not in ('BOLETOS', 'RECIBOS'):
            raise ValueError('tipo_mensagem deve ser BOLETOS ou RECIBOS.')


class NotificacaoUseCase:
    def __init__(self, database, notificacoes, fornecedores, mensagens):
        self.database, self.notificacoes = database, notificacoes
        self.fornecedores, self.mensagens = fornecedores, mensagens

    def find_all(self):
        return self.notificacoes.find_all()

    def find_by_id(self, identifier):
        return self.notificacoes.find_by_id(identifier)

    def create(self, entity):
        with self.database.transaction() as connection:
            self._validar_relacoes(entity, connection)
            return self.notificacoes.create(entity, connection)

    def update(self, identifier, entity):
        with self.database.transaction() as connection:
            self._validar_relacoes(entity, connection)
            return self.notificacoes.update(identifier, entity, connection)

    def delete(self, identifier):
        return self.notificacoes.delete(identifier)

    def _validar_relacoes(self, entity, connection):
        supplier = self.fornecedores.find_by_id(entity.id_fornecedor, connection)
        if supplier is None:
            raise LookupError('Fornecedor da notificação não encontrado.')
        if entity.mensagem_id not in (None, 0):
            message = self.mensagens.find_by_id(entity.mensagem_id, connection)
            if message is None or message.tipo_mensagem != 'BOLETOS':
                raise ValueError('Escolha uma mensagem existente do tipo BOLETOS.')
        entity.nome = supplier.nome


class FornecedorUseCase:
    def __init__(self, database, fornecedores):
        self.database, self.fornecedores = database, fornecedores

    def find_all(self):
        return self.fornecedores.find_all()

    def find_by_id(self, identifier):
        return self.fornecedores.find_by_id(identifier)

    def create(self, entity):
        return self.fornecedores.create(entity)

    def update(self, identifier, entity):
        return self.fornecedores.update(identifier, entity)

    def delete(self, identifier):
        with self.database.transaction() as connection:
            if self._tem_vinculos(identifier, connection):
                raise ValueError('Fornecedor com histórico não pode ser excluído.')
            return self.fornecedores.delete(identifier, connection)

    @staticmethod
    def _tem_vinculos(identifier, connection):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.columns
                WHERE table_schema=DATABASE() AND
                (COLUMN_NAME IN ('id_entidade', 'id_fornecedor') OR
                 (TABLE_NAME LIKE 'fornecimento_diario_%' AND COLUMN_NAME='id'))""")
            references = cursor.fetchall()
            return FornecedorUseCase._has_rows(cursor, references, identifier)

    @staticmethod
    def _has_rows(cursor, references, identifier):
        for reference in references:
            table = reference['TABLE_NAME'].replace('`', '``')
            column = reference['COLUMN_NAME'].replace('`', '``')
            cursor.execute(f'SELECT 1 FROM `{table}` WHERE `{column}`=%s LIMIT 1', (identifier,))
            if cursor.fetchone():
                return True
        return False
