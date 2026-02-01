from datetime import datetime
from database import db
from werkzeug.security import generate_password_hash, check_password_hash


class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # 'gerente' ou 'vendedor'
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    def set_senha(self, senha):
        self.senha_hash = generate_password_hash(senha)

    def check_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)


class Cliente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(150), nullable=False)
    cpf = db.Column(db.String(14))
    telefone = db.Column(db.String(30))
    email = db.Column(db.String(120))
    rua = db.Column(db.String(200))
    numero = db.Column(db.String(20))
    bairro = db.Column(db.String(120))
    cidade = db.Column(db.String(120))
    data_nascimento = db.Column(db.Date)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)


class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(12), unique=True, nullable=False)
    nome = db.Column(db.String(150), nullable=False)
    descricao = db.Column(db.Text)
    preco = db.Column(db.Float, nullable=False, default=0.0)
    quantidade = db.Column(db.Integer, nullable=False, default=0)
    fornecedor_id = db.Column(db.Integer, db.ForeignKey('fornecedor.id'))


class Fornecedor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(150), nullable=False)
    cnpj = db.Column(db.String(30))
    telefone = db.Column(db.String(40))
    email = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    produtos = db.relationship('Produto', backref='fornecedor', lazy=True)


class Venda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(20), unique=True, nullable=False)

    total = db.Column(db.Float, nullable=False)

    desconto_percentual = db.Column(db.Float)

    pagamento = db.Column(db.String(20), nullable=False)
    parcelas = db.Column(db.Integer)
    valor_dado = db.Column(db.Float)
    troco = db.Column(db.Float)

    cliente_id = db.Column(db.Integer, db.ForeignKey('cliente.id'))
    cliente = db.relationship('Cliente', backref='vendas')

    vendedor_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    vendedor = db.relationship('Usuario', backref='vendas', lazy=True)

    criado_em = db.Column(db.DateTime, default=datetime.utcnow)
    itens = db.relationship('VendaItem', backref='venda', cascade='all, delete-orphan')


class VendaItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey('venda.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'), nullable=False)
    produto_nome = db.Column(db.String(150))
    quantidade = db.Column(db.Integer, nullable=False)
    preco_unit = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)

class Caixa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    usuario = db.relationship('Usuario', backref='caixas', lazy=True)

    aberto_em = db.Column(db.DateTime, default=datetime.utcnow)
    fechado_em = db.Column(db.DateTime)

    valor_inicial = db.Column(db.Float, nullable=False, default=0.0)
    valor_fechamento = db.Column(db.Float)

    status = db.Column(db.String(20), default='aberto')  
    observacao = db.Column(db.String(255))

    # relação com lançamentos financeiros vinculados a este caixa
    movimentos = db.relationship('Financeiro', backref='caixa', lazy=True)


class Financeiro(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(10), nullable=False)  
    descricao = db.Column(db.String(250))
    valor = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    caixa_id = db.Column(db.Integer, db.ForeignKey('caixa.id'))



