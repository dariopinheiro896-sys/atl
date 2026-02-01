import os
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from sqlalchemy import text

from database import db
from models import Usuario, Cliente, Produto, Fornecedor, Venda, VendaItem, Financeiro, Caixa
from utils import gerar_codigo_produto, gerar_codigo_venda

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "atl-dev-secret")

os.makedirs('instance', exist_ok=True)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(BASE_DIR, 'instance', 'perfumaria.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)

if not hasattr(Usuario, "get_id"):
    Usuario.get_id = lambda self: str(self.id)
if not hasattr(Usuario, "is_authenticated"):
    Usuario.is_authenticated = property(lambda self: True)
if not hasattr(Usuario, "is_active"):
    Usuario.is_active = property(lambda self: True)
if not hasattr(Usuario, "is_anonymous"):
    Usuario.is_anonymous = property(lambda self: False)


@login_manager.user_loader
def load_user(user_id: str):
    return Usuario.query.get(int(user_id))


def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.tipo not in roles:
                flash("Acesso negado para o seu perfil.", "danger")
                return redirect(url_for('pdv' if current_user.tipo == 'vendedor' else 'index'))
            return fn(*args, **kwargs)
        return wrapper
    return deco


def ensure_cliente_address_columns():
    with app.app_context():
        cols = {r[1] for r in db.session.execute(text("PRAGMA table_info(cliente);")).fetchall()}
        alter_cmds = []
        if "rua" not in cols:
            alter_cmds.append("ALTER TABLE cliente ADD COLUMN rua VARCHAR(200)")
        if "numero" not in cols:
            alter_cmds.append("ALTER TABLE cliente ADD COLUMN numero VARCHAR(20)")
        if "bairro" not in cols:
            alter_cmds.append("ALTER TABLE cliente ADD COLUMN bairro VARCHAR(120)")
        if "cidade" not in cols:
            alter_cmds.append("ALTER TABLE cliente ADD COLUMN cidade VARCHAR(120)")
        if "cpf" not in cols:
            alter_cmds.append("ALTER TABLE cliente ADD COLUMN cpf VARCHAR(14)")
        if "data_nascimento" not in cols:
            alter_cmds.append("ALTER TABLE cliente ADD COLUMN data_nascimento DATE")
        for cmd in alter_cmds:
            db.session.execute(text(cmd))
        if alter_cmds:
            db.session.commit()


def ensure_produto_fornecedor_column():
    with app.app_context():
        cols = {r[1] for r in db.session.execute(text("PRAGMA table_info(produto);")).fetchall()}
        if "fornecedor_id" not in cols:
            db.session.execute(text(
                "ALTER TABLE produto ADD COLUMN fornecedor_id INTEGER REFERENCES fornecedor(id)"
            ))
            db.session.commit()


def ensure_venda_extra_columns():
    with app.app_context():
        cols = {r[1] for r in db.session.execute(text("PRAGMA table_info(venda);")).fetchall()}
        alter_cmds = []
        if "vendedor_id" not in cols:
            alter_cmds.append("ALTER TABLE venda ADD COLUMN vendedor_id INTEGER REFERENCES usuario(id)")
        if "desconto_percentual" not in cols:
            alter_cmds.append("ALTER TABLE venda ADD COLUMN desconto_percentual REAL")
        for cmd in alter_cmds:
            db.session.execute(text(cmd))
        if alter_cmds:
            db.session.commit()


def ensure_financeiro_caixa_column():
    with app.app_context():
        cols = {r[1] for r in db.session.execute(text("PRAGMA table_info(financeiro);")).fetchall()}
        if "caixa_id" not in cols:
            db.session.execute(text(
                "ALTER TABLE financeiro ADD COLUMN caixa_id INTEGER REFERENCES caixa(id)"
            ))
            db.session.commit()


with app.app_context():
    db.create_all()
    ensure_cliente_address_columns()
    ensure_produto_fornecedor_column()
    ensure_venda_extra_columns()
    ensure_financeiro_caixa_column()
    if Usuario.query.count() == 0:
        g = Usuario(username="gerente", tipo="gerente"); g.set_senha("1234")
        v1 = Usuario(username="vendedor1", tipo="vendedor"); v1.set_senha("1234")
        v2 = Usuario(username="vendedor2", tipo="vendedor"); v2.set_senha("1234")
        db.session.add_all([g, v1, v2])
        db.session.commit()
        print("✅ Usuários criados: gerente/1234, vendedor1/1234, vendedor2/1234")

def get_caixa_aberto(usuario_id: int):
    return (
        Caixa.query
        .filter_by(usuario_id=usuario_id, status='aberto')
        .order_by(Caixa.aberto_em.desc())
        .first()
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        senha = request.form.get("senha", "")
        user = Usuario.query.filter(db.func.lower(Usuario.username) == username).first()
        if user and user.check_senha(senha):
            login_user(user)
            flash(f"Bem-vindo, {user.username}!", "success")
            return redirect(url_for('index' if user.tipo == 'gerente' else 'pdv'))
        flash("Usuário ou senha inválidos.", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Sessão encerrada.", "success")
    return redirect(url_for("login"))


@app.route('/')
@login_required
def index():
    hoje = date.today()
    inicio_mes = hoje.replace(day=1)
    vendas_mes = Venda.query.filter(Venda.criado_em >= datetime.combine(inicio_mes, datetime.min.time())).all()
    total_mes = sum(v.total for v in vendas_mes) if vendas_mes else 0.0

    vendas_hoje = Venda.query.filter(db.func.date(Venda.criado_em) == hoje).all()
    resumo_dia = {'qtd': len(vendas_hoje)}

    aniversariantes_hoje = Cliente.query.filter(
        db.func.strftime('%m-%d', Cliente.data_nascimento) == hoje.strftime('%m-%d')
    ).all()

    ultimas = Venda.query.order_by(Venda.criado_em.desc()).limit(5).all()
    return render_template(
        'index.html',
        resumo_mes={'total': total_mes},
        resumo_dia=resumo_dia,
        total_produtos=Produto.query.count(),
        total_fornecedores=Fornecedor.query.count(),
        ultimas_vendas=ultimas,
        aniversariantes_hoje=aniversariantes_hoje
    )


@app.route('/estoque')
@login_required
@role_required('gerente')
def estoque():
    produtos = Produto.query.order_by(Produto.nome).all()
    fornecedores = Fornecedor.query.order_by(Fornecedor.nome).all()
    return render_template('estoque.html', produtos=produtos, fornecedores=fornecedores)


@app.route('/estoque/adicionar', methods=['POST'])
@login_required
@role_required('gerente')
def add_produto():
    fornecedor_id = request.form.get('fornecedor_id') or None

    p = Produto(
        codigo=gerar_codigo_produto(),
        nome=request.form['nome'],
        descricao=request.form.get('descricao'),
        preco=float(request.form['preco']),
        quantidade=int(request.form['quantidade']),
        fornecedor_id=int(fornecedor_id) if fornecedor_id else None
    )
    db.session.add(p)
    db.session.commit()
    flash('Produto cadastrado!', 'success')
    return redirect(url_for('estoque'))


@app.route('/estoque/remover/<int:pid>', methods=['POST'])
@login_required
@role_required('gerente')
def del_produto(pid):
    p = Produto.query.get_or_404(pid)
    db.session.delete(p)
    db.session.commit()
    flash('Produto removido.', 'warning')
    return redirect(url_for('estoque'))


@app.route('/estoque/ajustar/<int:pid>', methods=['POST'])
@login_required
@role_required('gerente')
def ajustar_estoque(pid):
    p = Produto.query.get_or_404(pid)
    try:
        qtd = int(request.form.get('quantidade') or 0)
    except ValueError:
        qtd = 0
    operacao = request.form.get('operacao')

    if qtd <= 0:
        flash('Informe uma quantidade válida para ajuste.', 'danger')
        return redirect(url_for('estoque'))

    if operacao == 'adicionar':
        p.quantidade += qtd
        msg = 'Quantidade adicionada ao estoque.'
    elif operacao == 'remover':
        p.quantidade = max(0, p.quantidade - qtd)
        msg = 'Quantidade removida do estoque.'
    else:
        flash('Operação de ajuste inválida.', 'danger')
        return redirect(url_for('estoque'))

    db.session.commit()
    flash(msg, 'success')
    return redirect(url_for('estoque'))


@app.route('/fornecedores')
@login_required
@role_required('gerente')
def fornecedores():
    lista = Fornecedor.query.order_by(Fornecedor.nome).all()
    return render_template('fornecedores.html', fornecedores=lista)


@app.route('/fornecedores/adicionar', methods=['POST'])
@login_required
@role_required('gerente')
def add_fornecedor():
    f = Fornecedor(
        nome=request.form['nome'],
        cnpj=request.form.get('cnpj'),
        telefone=request.form.get('telefone'),
        email=request.form.get('email')
    )
    db.session.add(f)
    db.session.commit()
    flash('Fornecedor cadastrado!', 'success')
    return redirect(url_for('fornecedores'))


@app.route('/fornecedores/<int:fornecedor_id>/editar', methods=['GET', 'POST'])
@login_required
@role_required('gerente')
def editar_fornecedor(fornecedor_id):
    fornecedor = Fornecedor.query.get_or_404(fornecedor_id)

    if request.method == 'POST':
        fornecedor.nome = request.form['nome']
        fornecedor.cnpj = request.form.get('cnpj')
        fornecedor.telefone = request.form.get('telefone')
        fornecedor.email = request.form.get('email')
        db.session.commit()
        flash('Fornecedor atualizado com sucesso!', 'success')
        return redirect(url_for('fornecedores'))

    return render_template('editar_fornecedor.html', fornecedor=fornecedor)


@app.route('/clientes')
@login_required
def clientes():
    lista = Cliente.query.order_by(Cliente.nome).all()
    return render_template('clientes.html', clientes=lista)


@app.route('/clientes/adicionar', methods=['POST'])
@login_required
def add_cliente():
    data_nasc_str = request.form.get('data_nascimento')
    data_nasc = datetime.strptime(data_nasc_str, '%Y-%m-%d').date() if data_nasc_str else None

    c = Cliente(
        nome=request.form['nome'],
        cpf=request.form.get('cpf'),
        telefone=request.form.get('telefone'),
        email=request.form.get('email'),
        rua=request.form.get('rua'),
        numero=request.form.get('numero'),
        bairro=request.form.get('bairro'),
        cidade=request.form.get('cidade'),
        data_nascimento=data_nasc
    )
    db.session.add(c)
    db.session.commit()
    flash('Cliente cadastrado!', 'success')
    return redirect(url_for('clientes'))


@app.route('/clientes/<int:cliente_id>/editar', methods=['GET', 'POST'])
@login_required
def editar_cliente(cliente_id):
    cliente = Cliente.query.get_or_404(cliente_id)

    if request.method == 'POST':
        cliente.nome = request.form['nome']
        cliente.cpf = request.form.get('cpf')
        cliente.telefone = request.form.get('telefone')
        cliente.email = request.form.get('email')
        cliente.rua = request.form.get('rua')
        cliente.numero = request.form.get('numero')
        cliente.bairro = request.form.get('bairro')
        cliente.cidade = request.form.get('cidade')

        data_nasc_str = request.form.get('data_nascimento')
        cliente.data_nascimento = datetime.strptime(data_nasc_str, '%Y-%m-%d').date() if data_nasc_str else None

        db.session.commit()
        flash('Dados do cliente atualizados!', 'success')
        return redirect(url_for('clientes'))

    return render_template('editar_cliente.html', cliente=cliente)


@app.route('/clientes/<int:cliente_id>/historico')
@login_required
def historico_cliente(cliente_id):
    cliente = Cliente.query.get_or_404(cliente_id)

    vendas = (
        Venda.query
        .filter_by(cliente_id=cliente.id)
        .order_by(Venda.criado_em.desc())
        .all()
    )

    total_geral = sum(v.total for v in vendas) if vendas else 0
    qtd_vendas = len(vendas)

    return render_template(
        'historico_cliente.html',
        cliente=cliente,
        vendas=vendas,
        total_geral=total_geral,
        qtd_vendas=qtd_vendas
    )


@app.route('/pdv')
@login_required
def pdv():
    produtos = Produto.query.filter(Produto.quantidade > 0).order_by(Produto.nome).all()
    clientes = Cliente.query.order_by(Cliente.nome).all()
    return render_template('vendas.html', produtos=produtos, clientes=clientes)


@app.route('/vendas/finalizar', methods=['POST'])
@login_required
def finalizar_venda():
    produto_ids = request.form.getlist('produto_id')
    quantidades = request.form.getlist('quantidade')
    metodo = request.form['metodo']
    parcelas = int(request.form.get('parcelas') or 0)
    valor_dado = float(request.form.get('valor_dado') or 0.0)
    troco = float(request.form.get('troco') or 0.0)
    cliente_id = request.form.get('cliente_id') or None

    desconto_str = request.form.get('desconto_percentual') or ''
    try:
        desconto_percentual = float(desconto_str.replace(',', '.')) if desconto_str.strip() != '' else 0.0
    except ValueError:
        desconto_percentual = 0.0

    if desconto_percentual < 0:
        desconto_percentual = 0.0
    if desconto_percentual > 100:
        desconto_percentual = 100.0

    if not produto_ids:
        flash('Adicione pelo menos um produto.', 'danger')
        return redirect(url_for('pdv'))

    total_bruto = 0.0
    itens_tmp = []
    for pid, q in zip(produto_ids, quantidades):
        p = Produto.query.get(int(pid))
        qtd = int(q)
        if not p or qtd < 1 or p.quantidade < qtd:
            flash(f'Estoque insuficiente para {p.nome if p else "produto"}', 'danger')
            return redirect(url_for('pdv'))
        subtotal = round(p.preco * qtd, 2)
        total_bruto += subtotal
        itens_tmp.append((p, qtd, subtotal))

    desconto_valor = 0.0
    if desconto_percentual > 0:
        desconto_valor = round(total_bruto * (desconto_percentual / 100.0), 2)
    total = round(total_bruto - desconto_valor, 2)

    if metodo.lower() == 'dinheiro':
        if valor_dado < total:
            flash('Valor recebido menor que o total da venda.', 'danger')
            return redirect(url_for('pdv'))
        troco = round(valor_dado - total, 2)

    caixa_atual = get_caixa_aberto(current_user.id)

    venda = Venda(
        codigo=gerar_codigo_venda(),
        total=total,
        desconto_percentual=desconto_percentual if desconto_percentual > 0 else None,
        pagamento=metodo,
        parcelas=(parcelas or None),
        valor_dado=valor_dado if metodo == 'dinheiro' else None,
        troco=troco if metodo == 'dinheiro' else 0.0,
        cliente_id=int(cliente_id) if cliente_id else None,
        vendedor_id=current_user.id
    )
    db.session.add(venda)
    db.session.flush()

    for p, qtd, subtotal in itens_tmp:
        db.session.add(VendaItem(
            venda_id=venda.id,
            produto_id=p.id,
            produto_nome=p.nome,
            quantidade=qtd,
            preco_unit=p.preco,
            subtotal=subtotal
        ))
        p.quantidade -= qtd

    movimento = Financeiro(
        tipo='entrada',
        descricao=f'Venda {venda.codigo} via {metodo}',
        valor=total,
        caixa_id=caixa_atual.id if caixa_atual else None
    )
    db.session.add(movimento)

    db.session.commit()
    if not caixa_atual:
        flash('Venda registrada, mas não há caixa aberto vinculado a este usuário.', 'warning')
    else:
        flash(f'Venda {venda.codigo} concluída! Total: R$ {total:.2f} | Troco: R$ {troco:.2f}', 'success')
    return redirect(url_for('recibo', venda_id=venda.id))


@app.route('/vendas/recibo/<int:venda_id>')
@login_required
def recibo(venda_id):
    v = Venda.query.get_or_404(venda_id)
    itens = VendaItem.query.filter_by(venda_id=venda_id).all()
    cliente = v.cliente
    return render_template('recibo.html', venda=v, itens=itens, cliente=cliente)


@app.route('/financeiro')
@login_required
def financeiro():
    registros = Financeiro.query.order_by(Financeiro.created_at.desc()).all()
    saldo = sum(r.valor if r.tipo == 'entrada' else -r.valor for r in registros)
    return render_template('financeiro.html', registros=registros, saldo=saldo)


@app.route('/financeiro/adicionar', methods=['POST'])
@login_required
@role_required('gerente')
def add_financeiro():
    valor = float(request.form['valor'])
    tipo = request.form['tipo']
    descricao = request.form['descricao']

    caixa_atual = get_caixa_aberto(current_user.id)

    movimento = Financeiro(
        tipo=tipo,
        descricao=descricao,
        valor=valor,
        caixa_id=caixa_atual.id if caixa_atual else None
    )
    db.session.add(movimento)
    db.session.commit()

    if not caixa_atual:
        flash('Movimentação registrada, mas não há caixa aberto vinculado a este usuário.', 'warning')
    else:
        flash('Movimentação registrada e vinculada ao caixa atual.', 'success')
    return redirect(url_for('financeiro'))


@app.route('/relatorios')
@login_required
def relatorios():
    hoje = date.today()
    inicio_semana = hoje - timedelta(days=hoje.weekday())
    inicio_mes = hoje.replace(day=1)

    q_dia = Venda.query.filter(db.func.date(Venda.criado_em) == hoje).all()
    q_semana = Venda.query.filter(Venda.criado_em >= datetime.combine(inicio_semana, datetime.min.time())).all()
    q_mes = Venda.query.filter(Venda.criado_em >= datetime.combine(inicio_mes, datetime.min.time())).all()

    soma = lambda xs: sum(v.total for v in xs) if xs else 0.0
    resumo = {
        'dia': {'qtd': len(q_dia), 'total': soma(q_dia)},
        'semana': {'qtd': len(q_semana), 'total': soma(q_semana)},
        'mes': {'qtd': len(q_mes), 'total': soma(q_mes)}
    }

    vendas = Venda.query.order_by(Venda.criado_em.desc()).limit(50).all()

    vendedores_resumo = (
        db.session.query(
            Usuario.username.label('vendedor'),
            db.func.count(Venda.id).label('qtd'),
            db.func.sum(Venda.total).label('total')
        )
        .join(Venda, Venda.vendedor_id == Usuario.id)
        .group_by(Usuario.id, Usuario.username)
        .order_by(db.func.sum(Venda.total).desc())
        .all()
    )

    return render_template('relatorios.html', resumo=resumo, vendas=vendas, vendedores_resumo=vendedores_resumo)


@app.route('/api/top_vendidos')
@login_required
def api_top_vendidos():
    period = (request.args.get('period') or 'mes').lower()
    hoje = date.today()
    if period == 'dia':
        dt_ini = datetime.combine(hoje, datetime.min.time())
    elif period == 'semana':
        inicio_semana = hoje - timedelta(days=hoje.weekday())
        dt_ini = datetime.combine(inicio_semana, datetime.min.time())
    else:
        dt_ini = datetime.combine(hoje.replace(day=1), datetime.min.time())

    q = (db.session.query(VendaItem.produto_nome.label('produto'),
                          db.func.sum(VendaItem.quantidade).label('qtd'))
         .join(Venda, VendaItem.venda_id == Venda.id)
         .filter(Venda.criado_em >= dt_ini)
         .group_by(VendaItem.produto_nome)
         .order_by(db.func.sum(VendaItem.quantidade).desc())
         .limit(5).all())
    data = {'labels': [r.produto for r in q], 'values': [int(r.qtd) for r in q]}
    return jsonify(data)

@app.route('/caixa')
@login_required
def caixa():
    caixa_aberto = get_caixa_aberto(current_user.id)
    caixas = (
        Caixa.query
        .filter_by(usuario_id=current_user.id)
        .order_by(Caixa.aberto_em.desc())
        .all()
    )

    movimentos_atual = []
    saldo_atual = 0.0
    valor_esperado_atual = None
    pagamentos_resumo = {}

    if caixa_aberto:
        movimentos_atual = (
            Financeiro.query
            .filter_by(caixa_id=caixa_aberto.id)
            .order_by(Financeiro.created_at)
            .all()
        )
        saldo_atual = sum(m.valor if m.tipo == 'entrada' else -m.valor for m in movimentos_atual)

        valor_esperado_atual = (caixa_aberto.valor_inicial or 0) + saldo_atual

        fim_periodo = caixa_aberto.fechado_em or datetime.utcnow()
        vendas_caixa = (
            Venda.query
            .filter(
                Venda.vendedor_id == current_user.id,
                Venda.criado_em >= caixa_aberto.aberto_em,
                Venda.criado_em <= fim_periodo
            )
            .all()
        )
        for v in vendas_caixa:
            forma = (v.pagamento or 'desconhecido').lower()
            pagamentos_resumo.setdefault(forma, 0.0)
            pagamentos_resumo[forma] += v.total or 0.0
    caixas_resumo = {}
    for c in caixas:
        movs = Financeiro.query.filter_by(caixa_id=c.id).all()
        saldo_movs = sum(m.valor if m.tipo == 'entrada' else -m.valor for m in movs)
        esperado = (c.valor_inicial or 0) + saldo_movs
        if c.valor_fechamento is not None:
            diferenca = round((c.valor_fechamento or 0) - esperado, 2)
        else:
            diferenca = None
        caixas_resumo[c.id] = {
            'esperado': esperado,
            'diferenca': diferenca,
        }

    return render_template(
        'caixa.html',
        caixa_aberto=caixa_aberto,
        caixas=caixas,
        movimentos_atual=movimentos_atual,
        saldo_atual=saldo_atual,
        valor_esperado_atual=valor_esperado_atual,
        pagamentos_resumo=pagamentos_resumo,
        caixas_resumo=caixas_resumo
    )


@app.route('/caixa/abrir', methods=['POST'])
@login_required
@role_required('gerente')   
def abrir_caixa():
    valor_inicial_str = request.form.get('valor_inicial') or '0'
    observacao = request.form.get('observacao') or ''

    try:
        valor_inicial = float(valor_inicial_str.replace(',', '.'))
    except ValueError:
        flash('Valor inicial inválido.', 'danger')
        return redirect(url_for('caixa'))

    caixa_aberto = get_caixa_aberto(current_user.id)
    if caixa_aberto:
        flash('Você já possui um caixa aberto.', 'warning')
        return redirect(url_for('caixa'))

    novo_caixa = Caixa(
        usuario_id=current_user.id,
        valor_inicial=valor_inicial,
        status='aberto',
        observacao=observacao
    )
    db.session.add(novo_caixa)
    db.session.commit()
    flash('Caixa aberto com sucesso.', 'success')
    return redirect(url_for('caixa'))


@app.route('/caixa/fechar', methods=['POST'])
@login_required
@role_required('gerente')   
def fechar_caixa():
    caixa_aberto = get_caixa_aberto(current_user.id)
    if not caixa_aberto:
        flash('Não há caixa aberto para este usuário.', 'warning')
        return redirect(url_for('caixa'))

    valor_fechamento_str = request.form.get('valor_fechamento') or '0'
    try:
        valor_fechamento = float(valor_fechamento_str.replace(',', '.'))
    except ValueError:
        flash('Valor de fechamento inválido.', 'danger')
        return redirect(url_for('caixa'))

    caixa_aberto.valor_fechamento = valor_fechamento
    caixa_aberto.fechado_em = datetime.utcnow()
    caixa_aberto.status = 'fechado'
    db.session.commit()

    flash('Caixa fechado com sucesso.', 'success')
    return redirect(url_for('caixa'))


if __name__ == '__main__':
    app.run(debug=True)





