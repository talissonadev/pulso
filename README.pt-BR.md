# Pulso

**Satisfação do cliente que vira ranking do time.**

O Pulso envia pesquisas de CSAT e NPS pelo WhatsApp, liga cada resposta ao gestor e ao social media
que atenderam aquele cliente e transforma tudo isso, junto com produtividade, renovações, vendas e
receita retida, em pontos no mês e no acumulado do ano.

É a recriação em código aberto de um sistema que eu construí para uma empresa real, onde ele roda em
produção há mais de um ano. Só o nome da empresa fica em sigilo; veja [Sobre](#sobre).

[![CI](https://github.com/talissonadev/pulso/actions/workflows/ci.yml/badge.svg)](https://github.com/talissonadev/pulso/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)
![Cobertura 100%](https://img.shields.io/badge/cobertura-100%25-3dd68c)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-f2c45c)](LICENSE)

[Read in English](README.md) · [Demo no ar](https://talissonadev.github.io/pulso/) (dados fictícios)

![Painel do Pulso: indicadores da empresa, pódio do mês e pontos por métrica](docs/img/dashboard.png)

## Por quê

A pesquisa de satisfação costuma terminar numa planilha que ninguém liga a quem fez o trabalho. O
ranking do time é refeito à mão todo mês, e o acumulado do ano costuma sair errado porque alguém tira
a média das porcentagens mensais. O Pulso fecha esse ciclo:

- **Uma pesquisa por projeto ativo e por mês**, no grupo do cliente no WhatsApp ou no privado.
- **A atribuição acontece no servidor.** O link leva o número da pesquisa assinado, então quem
  responde não consegue mudar quem está sendo avaliado.
- **A mesma conta todo mês**, a partir de regras de pontuação que você edita como dado, não como
  código.
- **Dois rankings**: o do mês e o do ano até o mês.

## Como funciona

```mermaid
flowchart LR
    P[(Projetos, clientes<br/>e pessoas)] --> D[pulso dispatch]
    D -- "link assinado" --> W[WhatsApp<br/>Evolution API · Cloud API]
    W --> C((Cliente))
    C --> F[Typeform]
    F -- "webhook + HMAC" --> A[FastAPI<br/>/webhooks/typeform]
    A --> DB[(SQLite / Postgres)]
    DB --> K[Indicadores<br/>mês · ano até o mês]
    R[rules/default.toml] --> S[pontuação]
    K --> S --> RK[rankings]
    RK --> UI[painel]
    RK --> J[JSON]
```

Mais detalhes em [docs/architecture.md](docs/architecture.md).

## Para rodar

Você precisa do [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pulso demo     # dados de exemplo da Cidadela, uma agência fictícia, e os dados do painel
uv run pulso serve    # API e painel em http://127.0.0.1:8000
```

Ou abra `dashboard/index.html` direto do disco: os dados também vêm num script.

| Comando | O que faz |
|---|---|
| `pulso dispatch 2026-11 --dry-run` | mostra as mensagens de novembro sem enviar |
| `pulso ranking 2026-11 --scope ytd --role social_media` | imprime um ranking no terminal |
| `pulso export 2026-11` | grava os dados do painel a partir do banco atual |
| `pulso seed --seed 8` | recria o banco com outra amostra |

A configuração fica em variáveis de ambiente; veja o [.env.example](.env.example).

## As regras de pontuação são dados

```toml
[[roles.account_manager.metrics]]
key = "csat"
label = "CSAT"
min_samples = 3          # com menos respostas que isso, a métrica não conta no mês
bands = [
  { threshold = 90, points = 30 },
  { threshold = 80, points = 20 },
  { threshold = 70, points = 10 },
]
```

Edite [src/pulso/rules/default.toml](src/pulso/rules/default.toml) ou aponte `PULSO_RULES` para o seu
arquivo. As regras são conferidas ao carregar: métrica desconhecida, faixa repetida e faixa que paga
mais por um resultado pior são recusadas com uma mensagem clara.

| Métrica | Definição |
|---|---|
| `csat` | parcela das respostas com nota 4 ou 5 numa escala de 1 a 5 |
| `nps` | % de promotores (9-10) menos % de detratores (0-6) |
| `person_score` | média da nota dada ao gestor ou ao social media (1-5) |
| `productivity` | tarefas entregues no prazo / tarefas do período |
| `renewal_rate` | renovações fechadas / renovações previstas |
| `sales` | vendas fechadas (pontos por venda, com teto) |
| `nrr` | receita recorrente no fim do período das contas ativas no início / a receita delas no início |
| `logo_churn` | contas perdidas / contas ativas no início |

O acumulado do ano soma as respostas brutas, nunca tira a média das porcentagens de cada mês. Os
pontos do ano são a soma dos pontos de cada mês, como num campeonato
([ADR 0004](docs/decisions/0004-year-to-date.md)).

## Segurança

- **Links assinados e com validade.** HMAC-SHA256 sobre o número da pesquisa e a data de expiração,
  no fragmento da URL, que o navegador nunca envia a servidores nem a logs.
- **Webhooks conferidos.** O cabeçalho `Typeform-Signature` é verificado com comparação em tempo
  constante.
- **Entrada idempotente.** Webhook repetido e segunda resposta à mesma pesquisa são ignorados, com
  restrição única no banco, não só com uma checagem.
- **Em produção, falha fechada.** Com `PULSO_ENV=production` o app não sobe com o segredo padrão nem
  sem o segredo do webhook, e se recusa a trocar dados reais por amostra.
- **Nenhum telefone nos logs.** O destinatário aparece mascarado sempre que é impresso.
- **A amostra não alcança ninguém.** Os telefones de exemplo usam o DDD 00, que não existe.

Para reportar uma vulnerabilidade, veja o [SECURITY.md](SECURITY.md).

## WhatsApp

| Adaptador | Quando usar |
|---|---|
| `console` (padrão) | desenvolvimento: as mensagens são impressas, não enviadas |
| `evolution` | você usa um gateway [Evolution API](https://github.com/EvolutionAPI/evolution-api); alcança grupos |
| `whatsapp_cloud` | você usa a API oficial do WhatsApp Business; modelo aprovado, só conversas privadas |

Para um provedor novo basta uma classe com o método `send(message) -> str`
([ADR 0003](docs/decisions/0003-messaging-port.md)).

## Desenvolvimento

```bash
uv run pytest          # 148 testes, 100% de cobertura de ramos, testes de propriedade com Hypothesis
uv run ruff check .    # lint, incluindo regras de segurança
uv run ruff format .   # formatação
uv run mypy            # checagem de tipos estrita
```

O CI roda os quatro no Python 3.12 a 3.15 a cada push e pull request.

## Decisões

1. [Regras como dado](docs/decisions/0001-rules-as-data.md)
2. [Links de pesquisa assinados](docs/decisions/0002-signed-survey-links.md)
3. [Mensageria atrás de uma porta](docs/decisions/0003-messaging-port.md)
4. [Ano até o mês: valores somados na fonte, pontos somados por mês](docs/decisions/0004-year-to-date.md)
5. [Entrada idempotente](docs/decisions/0005-idempotent-intake.md)

## Limitações e próximos passos

- Cada conta mantém o mesmo gestor e o mesmo social media em todo o histórico. Troca de responsável
  pede uma tabela de histórico.
- A entrada de respostas fala o formato do webhook do Typeform; outros formulários pedem um leitor.
- Próximos: migrações de banco com Alembic, alerta de detrator que abre uma tarefa, importação do
  ClickUp e de CRMs para os números de atividade.

## Sobre

Pulso é o nome que dei ao sistema de satisfação e ranking que eu construí para uma aceleradora B2B
de marketing e vendas, cujo nome fica sob confidencialidade: ele mede o pulso de cada cliente, todo
mês. Lá, o ClickUp guarda os projetos e as pessoas, o Make e o n8n rodam os fluxos e o Typeform
recebe as respostas. O sistema está em produção há mais de um ano e segue em uso.

Este repositório recria esse sistema do zero, em código aberto. Ele não tem nada do código nem dos
dados originais: todos os nomes e números aqui são da **Cidadela**, uma empresa fictícia.

Feito por [Talisson Augusto](https://outzo.com.br) · [LinkedIn](https://www.linkedin.com/in/talissonaugusto/)

## Licença

[MIT](LICENSE)
