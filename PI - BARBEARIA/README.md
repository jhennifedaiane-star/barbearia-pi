# Sistema Web de Agendamento para Barbearia

Projeto em Flask + SQLite para gerenciamento de clientes, profissionais, serviços e agendamentos.

## Funcionalidades
- Login de administrador
- Cadastro, edição e exclusão de clientes
- Cadastro, edição e exclusão de profissionais
- Cadastro, edição e exclusão de serviços
- Criação e edição de agendamentos
- Validação de conflito de horário por profissional
- Alteração de status do atendimento
- Relatório simples por período

## Requisitos
- Python 3.10+
- Flask

## Como executar
```bash
python -m venv .venv
source .venv/bin/activate  # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Depois abra:
http://127.0.0.1:5000

## Login padrão
- E-mail: `admin@barbearia.local`
- Senha: `Admin@123`

## Observações
- O banco SQLite é criado automaticamente na primeira execução.
- Para produção, troque a `SECRET_KEY` e a senha padrão do administrador.
