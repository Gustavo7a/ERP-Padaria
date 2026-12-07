# 🥖 ERP & BI — Padaria Artesanal & Cafeteria

Sistema de Gestão Empresarial (ERP) e Inteligência de Negócios (BI) desenvolvido em **Python**, **Streamlit** e **PostgreSQL (Supabase)** para controle operacional, produtivo e financeiro de uma padaria artesanal e cafeteria.

Projeto desenvolvido para a disciplina de Sistemas de Informação / Banco de Dados no curso de **Bacharelado em Ciência da Computação — Universidade Federal do Agreste de Pernambuco (UFAPE)** (Semestre 2026.2).

---

## 🛠️ Stack Tecnológica

* **Linguagem & Interface:** Python 3, Streamlit
* **Banco de Dados & ORM:** PostgreSQL (hospedado no Supabase), SQLAlchemy, Pandas
* **Autenticação & Segurança:** Google OAuth 2.0 (controle de acesso e trilha de auditoria por e-mail do usuário)
* **Versionamento & Deploy:** GitHub e Streamlit Community Cloud

---

## 🏗️ Arquitetura do Projeto

A aplicação segue uma arquitetura em camadas para isolar regras de negócio, acesso a dados e interface:

```text
├── app.py                        # Ponto de entrada, autenticação e visão inicial
├── schema.sql                    # Script DDL consolidado (tabelas, constraints e índices)
├── requirements.txt              # Dependências do projeto
├── database/
│   └── connection.py             # Pool de conexão SQLAlchemy com PostgreSQL/Supabase
├── services/
│   └── auth_service.py           # Fluxo de login e proteção de rotas via Google OAuth 2.0
├── repositories/
│   ├── cadastros_repo.py         # CRUD de fornecedores, clientes, itens, catálogo e receitas
│   ├── compras_repo.py           # Cotação, pedidos de compra e recálculo de custo médio
│   ├── producao_repo.py          # Explosão de ficha técnica e apontamento de fornadas
│   ├── vendas_repo.py            # Operações de PDV, baixa de vitrine e lançamento de receitas
│   ├── estoque_repo.py           # Posição de inventário, Kardex e ajustes manuais
│   └── financeiro_repo.py        # Fluxo de caixa, lançamentos avulsos e baixa de títulos
└── pages/
    ├── cadastros.py              # Tela de Cadastros & Ficha Técnica
    ├── compras.py                # Tela de Compras & Cotação de Fornecedores
    ├── producao.py               # Tela de Ordens de Produção
    ├── vendas.py                 # Tela de Ponto de Venda (PDV)
    ├── estoque.py                # Tela de Controle de Estoque & Kardex
    └── financeiro.py             # Tela de Gestão Financeira & Contas
```

---

## ⚙️ Módulos e Regras de Negócio

### 1ª VA — Módulos Transacionais (Operacional)

1. **Cadastros & Ficha Técnica:**
   * Gerenciamento de fornecedores, clientes, insumos e produtos acabados com unidades de medida dinâmicas (`kg`, `g`, `L`, `ml`, `un`).
   * **Catálogo por Fornecedor:** vinculação dos insumos fornecidos e preços praticados por cada fornecedor.
   * **Ficha Técnica (Receitas):** composição de ingredientes por produto acabado com cálculo automático de custo unitário e margem de lucro.
2. **Compras & Cotação:**
   * Seleção orientada por insumo com comparação automática entre fornecedores e destaque para o **melhor preço**.
   * Divisão automática de carrinho multi-fornecedor em pedidos distintos.
   * Entrada no estoque (`ENTRADA_COMPRA`), atualização do **custo médio ponderado**, recálculo em cascata das fichas técnicas afetadas e geração automática de conta a pagar.
3. **Produção:**
   * Cálculo da capacidade máxima de produção com base no estoque atual dos insumos.
   * Explosão da ficha técnica com validação de disponibilidade e bloqueio transacional (`FOR UPDATE`).
   * Baixa automática dos insumos (`SAIDA_PRODUCAO`) e entrada dos produtos prontos na vitrine (`ENTRADA_PRODUCAO`).
4. **Vendas (PDV):**
   * Atendimento rápido para consumidor final (balcão) ou cliente cadastrado, com validação de saldo na vitrine.
   * Baixa imediata do estoque vendido (`SAIDA_VENDA`) e lançamento automático de receita no financeiro (quitada à vista/PIX/cartão ou pendente no crediário).
5. **Estoque & Kardex:**
   * Posição consolidada de inventário com alerta de estoque mínimo e valor imobilizado.
   * Extrato auditável (`movimentacoes_estoque`) filtrável por item e operação, além de ajustes manuais para perdas, quebras ou inventário (`AJUSTE_ENTRADA` e `AJUSTE_SAIDA`).
6. **Financeiro:**
   * Indicadores de saldo realizado em caixa, contas a receber, contas a pagar e saldo projetado.
   * Lançamento de despesas fixas/receitas extras e baixa de títulos pendentes.

### 2ª VA — Inteligência de Negócios (Em desenvolvimento)
* Dashboard analítico interativo com **Plotly** para análise de faturamento, margem por produto, curva ABC de insumos, giro de estoque e evolução do fluxo de caixa.

---

## 🚀 Como Executar Localmente

### 1. Clonar o repositório e criar o ambiente virtual
```bash
git clone [https://github.com/Gustavo7a/ERP-Padaria.git](https://github.com/Gustavo7a/ERP-Padaria.git)
cd ERP-Padaria
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configurar o Banco de Dados (Supabase / PostgreSQL)
1. Crie um projeto no **Supabase** (ou instância PostgreSQL local).
2. Abra o **SQL Editor** e execute o script completo disponível em `schema.sql`.

### 3. Configurar as variáveis de ambiente
Crie o arquivo `.streamlit/secrets.toml` na raiz do projeto com a string de conexão do banco e as credenciais do Google OAuth 2.0:

```toml
DATABASE_URL = "postgresql://usuario:senha@host:5432/postgres"

[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "chave_secreta_aleatoria"
client_id = "seu_client_id.apps.googleusercontent.com"
client_secret = "seu_client_secret"
server_metadata_url = "[https://accounts.google.com/.well-known/openid-configuration](https://accounts.google.com/.well-known/openid-configuration)"
```

### 4. Iniciar a aplicação
```bash
streamlit run app.py
```

---

## 👤 Autor

* **José Gustavo Andrade da Silva** — [@Gustavo7a](https://github.com/Gustavo7a)
* Bacharelado em Ciência da Computação — UFAPE