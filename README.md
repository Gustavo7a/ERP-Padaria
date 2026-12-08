# 🥖 ERP — Padaria Artesanal & Cafeteria

Sistema Integrado de Gestão Empresarial (ERP) desenvolvido em **Python**, **Streamlit** e **PostgreSQL (Supabase)** para o gerenciamento completo da operação de uma padaria artesanal e cafeteria — desde a cotação de insumos e explosão de receitas até o frente de caixa (PDV), controle de estoque (Kardex), fluxo financeiro e controle de acesso por perfis.

Projeto acadêmico desenvolvido para a disciplina de Banco de Dados / Engenharia de Software na **Universidade Federal do Agreste de Pernambuco (UFAPE — 2026.2)**, contemplando nesta entrega todos os módulos transacionais e de segurança da **1ª VA**.

---

## 🏗️ Arquitetura e Estrutura do Projeto

O sistema segue uma arquitetura em camadas, separando interface, regras de autenticação/autorização e persistência transacional no PostgreSQL:

```text
ERP-Padaria/
├── app.py                          # Ponto de entrada, resumo operacional e navegação
├── schema.sql                      # Script DDL completo das tabelas e restrições no PostgreSQL
├── requirements.txt                # Dependências Python do projeto
├── README.md                       # Documentação técnica e guia de execução
├── database/                       # Configuração e conexão com o banco PostgreSQL
├── repositories/                   # Camada de acesso a dados e transações SQL
│   ├── cadastros_repo.py           # CRUD de itens, fichas técnicas, fornecedores e clientes
│   ├── compras_repo.py             # Entradas de insumos, custo médio ponderado e contas a pagar
│   ├── producao_repo.py            # Ordens de produção e explosão automática de receitas
│   ├── vendas_repo.py              # Frente de caixa (PDV), baixa de vitrine e receitas
│   ├── estoque_repo.py             # Posição de estoque, Kardex e ajustes manuais/perdas
│   ├── financeiro_repo.py          # Fluxo de caixa, títulos a pagar/receber e baixas
│   └── usuarios_repo.py            # Gestão de usuários, perfis de acesso e status ativo
├── services/                       # Serviços transversais da aplicação
│   └── auth_service.py             # Autenticação Google OAuth 2.0 e validação de perfis (RBAC)
└── pages/                          # Módulos operacionais da interface Streamlit
    ├── cadastros.py                # Cadastros base, ficha técnica e gestão de usuários
    ├── compras.py                  # Registro de compras e comparativo de preços
    ├── producao.py                 # Ordens de produção e validação de insumos
    ├── vendas.py                   # Ponto de Venda (PDV)
    ├── estoque.py                  # Consulta de saldos, Kardex e inventário
    └── financeiro.py               # Controle financeiro e conciliação de títulos
```

---

## 🔐 Autenticação e Controle de Acesso (Google OAuth 2.0 + RBAC)

O acesso ao sistema combina **autenticação externa exclusiva via Google OAuth 2.0** (`st.login()` + `Authlib`) com **autorização baseada em perfis (RBAC)** persistida na tabela `usuarios` do PostgreSQL:

1. **Bloqueio Nativo no Google Cloud Console:** A aplicação utiliza o escopo `drive.metadata.readonly` em modo *Testando (Testing)* no Google Auth Platform, fazendo com que o próprio servidor do Google bloqueie (`Erro 403: access_denied`) contas fora da lista de usuários autorizados, sem necessidade de e-mails fixos no código-fonte.
2. **Inicialização Segura de Administradores:** O primeiro acesso em um banco vazio — ou e-mails listados em `admin_emails` no arquivo de segredos do ambiente — é promovido automaticamente ao perfil `ADMIN`.
3. **Gestão Dinâmica de Colaboradores:** Na aba **🔐 Usuários & Permissões** (em *Cadastros*), o administrador libera novos colaboradores informando o e-mail Google e o perfil correspondente, com proteção contra desativação do próprio usuário logado ou do último `ADMIN` ativo.

### Matriz de Permissões por Perfil

| Módulo (`pages/`) | `ADMIN` (Gerente) | `CAIXA` (Atendente) | `PRODUCAO` (Padeiro) |
| :--- | :---: | :---: | :---: |
| **Início (`app.py`)** | Liberado | Liberado | Liberado |
| **Cadastros, Ficha Técnica & Usuários** | Liberado | Bloqueado | Bloqueado |
| **Compras & Cotação de Fornecedores** | Liberado | Bloqueado | Bloqueado |
| **Produção (Ordens de Produção)** | Liberado | Bloqueado | Liberado |
| **Vendas / PDV (Frente de Caixa)** | Liberado | Liberado | Bloqueado |
| **Estoque (Saldos, Kardex e Ajustes)** | Liberado | Bloqueado | Liberado |
| **Financeiro (Fluxo de Caixa e Títulos)** | Liberado | Bloqueado | Bloqueado |

---

## 📦 Módulos Transacionais 

* **📋 Cadastros Base & Ficha Técnica (`pages/cadastros.py`):** Cadastro de matérias-primas (`INSUMO`) e produtos de vitrine (`PRODUTO_ACABADO`), composição de receitas com cálculo automático de custo unitário e margem bruta, cadastro de fornecedores com catálogo de preços ofertados (`fornecedor_itens`), cadastro de clientes e gestão de permissões de usuários.
* **🛒 Compras (`pages/compras.py`):** Registro de compras com comparativo de preços entre fornecedores, rateio de itens, atualização automática de estoque, recálculo de custo médio ponderado e geração de contas a pagar.
* **👨‍🍳 Produção (`pages/producao.py`):** Abertura de ordens de produção com explosão da ficha técnica, validação prévia de saldo de insumos, baixa automática de matérias-primas (`SAIDA_PRODUCAO`) e entrada de produtos acabados na vitrine (`ENTRADA_PRODUCAO`).
* **🧾 Vendas / PDV (`pages/vendas.py`):** Frente de caixa com validação de estoque disponível na vitrine, identificação de cliente (ou venda avulsa no balcão), baixa automática de estoque (`SAIDA_VENDA`) e lançamento financeiro de receita.
* **📊 Estoque (`pages/estoque.py`):** Posição consolidada de insumos e produtos acabados, alertas de estoque mínimo, trilha de auditoria completa (Kardex) e ajustes manuais de inventário ou perdas.
* **💰 Financeiro (`pages/financeiro.py`):** Resumo de entradas e saídas, lançamentos avulsos (despesas fixas/operacionais) e liquidação (baixa) de contas a pagar e a receber.

---

## ⚙️ Como Executar Localmente

### 1. Clonar o repositório e ativar o ambiente virtual
```bash
git clone [https://github.com/Gustavo7a/ERP-Padaria.git](https://github.com/Gustavo7a/ERP-Padaria.git)
cd ERP-Padaria
python3 -m venv .venv_linux
source .venv_linux/bin/activate
pip install -r requirements.txt
```

### 2. Criar a estrutura do banco no Supabase
Abra o **SQL Editor** do seu projeto no Supabase, cole o conteúdo de `schema.sql` e execute para criar todas as tabelas (incluindo a tabela `usuarios`).

### 3. Configurar o arquivo `.streamlit/secrets.toml`
Crie o arquivo `.streamlit/secrets.toml` na raiz do projeto (este arquivo é ignorado pelo Git):

```toml
DATABASE_URL = "postgresql://postgres.[SEU-PROJETO]:[SUA-SENHA]@[aws-0-us-west-2.pooler.supabase.com:5432/postgres](https://aws-0-us-west-2.pooler.supabase.com:5432/postgres)"

[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "sua-chave-secreta-aleatoria-com-32-caracteres"
client_id = "SEU_CLIENT_ID.apps.googleusercontent.com"
client_secret = "SEU_CLIENT_SECRET"
server_metadata_url = "[https://accounts.google.com/.well-known/openid-configuration](https://accounts.google.com/.well-known/openid-configuration)"
client_kwargs = { scope = "openid email profile [https://www.googleapis.com/auth/drive.metadata.readonly](https://www.googleapis.com/auth/drive.metadata.readonly)" }
admin_emails = ["seu-email@ufape.edu.br"]
```

### 4. Iniciar a aplicação
```bash
streamlit run app.py
```