import random, string

def gerar_codigo_produto():
    return 'P' + ''.join(random.choices(string.digits, k=7))

def gerar_codigo_venda():
    return 'V' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=7))
