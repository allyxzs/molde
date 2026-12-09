<div align="center">
  <img src="assets/logo.svg" alt="Logo do Molde" width="320" />
  <h3>Dados fictícios. Ideias reais.</h3>
  <p>Desenhe tabelas, defina regras e gere dados de teste reproduzíveis.</p>
  <p><img src="https://img.shields.io/badge/versão-0.1.0-B59AFF?style=flat-square" alt="versão 0.1.0" /> <img src="https://img.shields.io/badge/Python-FastAPI-2D243D?style=flat-square" alt="Python FastAPI" /> <img src="https://img.shields.io/badge/React-TypeScript-2D243D?style=flat-square" alt="React TypeScript" /> <img src="https://img.shields.io/badge/licença-MIT-2D243D?style=flat-square" alt="licença MIT" /></p>
</div>

---

## Dê forma aos seus próximos testes

O **Molde** gera conjuntos de dados totalmente fictícios a partir de regras visuais. Crie tabelas, escolha tipos e intervalos, ligue uma tabela à outra e repita o mesmo resultado usando a mesma **semente**. Um projeto de exemplo já vem com `produtos` e `pedidos`.

<div align="center"><img src="assets/demo.gif" alt="Demonstração ilustrada da configuração, geração e exportação de dados" width="900" /></div>

### O estúdio

<div align="center"><img src="assets/studio.png" alt="Prévia ilustrada do painel Molde com duas tabelas e dados gerados" width="900" /></div>

| Crie | Configure | Exporte |
|:--|:--|:--|
| Até 10 tabelas com `id` automático | Texto, inteiro, decimal, booleano, opções, data e referência | JSON com semente e hash do esquema |
| Até 20 campos por tabela | Valores únicos, vazios, intervalos, prefixos e escolhas | ZIP com um CSV por tabela |
| Referências para tabelas anteriores | Até 5.000 linhas por tabela e 10.000 no projeto | Receita JSON reutilizável |

<div align="center"><img src="assets/rules.png" alt="Prévia ilustrada do editor de regras antes da geração" width="900" /></div>

> As imagens e o GIF são **prévias ilustradas** do fluxo e da interface. Para ver uma amostra real, execute o aplicativo e clique em **Gerar dados**.

## Rode localmente

**Requisitos:** Python 3.11+ e Node.js 20+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
uvicorn molde.api:app --host 127.0.0.1 --port 8000
```

Em outro terminal:

```bash
cd web
npm ci
npm run dev
```

Abra **http://127.0.0.1:5173**. O projeto inicial já permite gerar 12 produtos e 30 pedidos; você também pode importar [`examples/catalogo.json`](examples/catalogo.json) em **Importar receita**. Em Windows, use `.venv\Scripts\activate` para ativar o ambiente virtual. A URL da API pode ser configurada em `VITE_API_URL`.

## Como a reprodução funciona

Um projeto define nome, semente e tabelas. O mesmo projeto com a mesma semente gera as mesmas linhas na mesma versão do gerador. O JSON exportado inclui `schema_sha256` para identificar as regras utilizadas.

```json
{
  "name": "exemplo",
  "seed": 702,
  "tables": [
    {
      "name": "produtos",
      "rows": 3,
      "fields": [
        { "name": "categoria", "kind": "enum", "choices": ["Casa", "Papelaria"] },
        { "name": "preco", "kind": "decimal", "min_value": 10, "max_value": 200 }
      ]
    }
  ]
}
```

As referências apontam para IDs de **tabelas anteriores**. Campos únicos têm sua capacidade verificada antes da geração quando possível; se as regras não permitirem valores suficientes, o app retorna um erro legível. Textos gerados usam combinações de palavras neutras, sem importar dados reais. Valores textuais iniciados por caracteres de fórmula são neutralizados no CSV para reduzir riscos ao abrir planilhas; o JSON preserva o valor original.

## Arquitetura

```mermaid
flowchart LR
    A[Receita] --> B[Validação]
    B --> C[Semente e gerador]
    C --> D[Prévia]
    D --> E[JSON]
    D --> F[CSV em ZIP]
```

- **Backend:** Python, Pydantic e FastAPI; a geração usa uma instância local de `random.Random`.
- **Interface:** React e TypeScript para editar tabelas, campos, relações e exportações.
- **Armazenamento:** resultados em memória por até 1 hora, limitados a cinco projetos recentes. Não há banco de dados, contas ou serviço externo.
- **Finalidade:** dados de teste e demonstração. O gerador não anonimiza bases reais e não produz números aleatórios adequados a segredos criptográficos.

### API

| Rota | Função |
|:--|:--|
| `POST /api/generate` | Valida a receita e gera tabelas com prévia das dez primeiras linhas. |
| `GET /api/exports/{id}/json` | Baixa o projeto gerado como JSON. |
| `GET /api/exports/{id}/csv` | Baixa um ZIP com CSV por tabela. |
| `GET /api/health` | Estado da API. |

## Testes

```bash
pip install -e '.[test]'
pytest -q
cd web && npm ci && npm run build
```

Os testes cobrem repetição por semente, integridade das referências, limites de domínio, exportações e neutralização de fórmulas em CSV.

<div align="center"><sub>Feito por <a href="https://github.com/allyxzs">allyxzs</a> · licença MIT · Molde v0.1.0</sub></div>
