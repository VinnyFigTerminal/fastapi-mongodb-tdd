# Store API com FastAPI, MongoDB e TDD

API de produtos baseada no desafio da DIO. O projeto separa os esquemas Pydantic, os casos de uso, a persistência com PyMongo assíncrono e as rotas FastAPI. Os preços são armazenados como `Decimal128` no MongoDB. [Projeto-base da DIO](https://github.com/digitalinnovationone/store_api)

## Executar

Com Python 3.11 ou superior, crie e ative um ambiente virtual e execute:

```bash
python -m pip install -r requirements-dev.txt
docker compose up -d --wait mongo
python -m uvicorn app.main:app --reload
```

A documentação interativa está em [localhost:8000/docs](http://localhost:8000/docs). A API usa `mongodb://127.0.0.1:27017` e o banco `store` por padrão. Configure `MONGO_URI` e `MONGO_DB` para alterar esses valores.

| Método | Rota | Resultado |
| --- | --- | --- |
| POST | `/products` | Cria um produto com `name` e `price`, retorna 201 |
| GET | `/products` | Lista produtos, com filtros opcionais `price_gt` e `price_lt` |
| GET | `/products/{id}` | Consulta por UUID |
| PATCH | `/products/{id}` | Atualiza os campos enviados e retorna o produto |
| DELETE | `/products/{id}` | Remove o produto e retorna 204 |

Exemplo de corpo de criação:

```json
{"name": "Bicicleta", "price": "6500.50"}
```

A consulta `GET /products?price_gt=5000&price_lt=8000` retorna apenas preços estritamente dentro do intervalo. No PATCH, `updated_at` recebe a data atual em UTC quando o cliente omite o campo. Também aceita uma data ISO 8601 com fuso quando o campo é informado. IDs inexistentes retornam 404, dados inválidos retornam 422 e falhas de inserção recebem uma mensagem de erro 500.

## Testar com Pytest

```bash
python -m pytest -q tests/test_unit.py
```

Os testes unitários validam os esquemas e os casos de uso com um repositório simulado. Para rodar também a integração, mantenha o MongoDB em execução e informe a conexão ao Pytest:

```powershell
$env:MONGO_TEST_URI = 'mongodb://127.0.0.1:27017'
python -m pytest -q
```

No Bash, use `MONGO_TEST_URI=mongodb://127.0.0.1:27017 python -m pytest -q`. Cada teste de integração usa um banco temporário com nome exclusivo e o remove ao terminar. Sem a variável, os testes de integração são marcados como pulados. O ciclo de TDD pode ser repetido adicionando um cenário que falhe, implementando o comportamento e refatorando com a suíte verde.
