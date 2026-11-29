# Arthur Bot — Amazon + SerpApi

## Instalação
1. Extraia o ZIP e abra a pasta no VS Code.
2. No terminal, execute `py -m pip install -r requirements.txt`.
3. Crie uma conta no provedor SerpApi e obtenha uma chave conforme os termos e requisitos da plataforma.
4. Copie `.env.example` para `.env` e preencha `SERPAPI_KEY` com a chave privada.
5. Execute `py app.py`.
6. Abra http://127.0.0.1:5000.

Documentação do endpoint: https://serpapi.com/amazon-product-api

## Funcionalidades
Consulta por ASIN na Amazon Brasil; exibe título, marca, preço, nota, quantidade de avaliações, vendedor, disponibilidade e imagem quando esses campos forem retornados; guarda histórico em JSON.

## Importante
SerpApi é um serviço externo. Confira a cota gratuita, preços, termos e requisitos atuais antes de usar. A chave fica no backend e não deve ser publicada.
Os dados podem estar ausentes ou desatualizados. A avaliação exibida é uma triagem informativa, não uma certificação nem garantia de segurança. Uma boa nota do produto não comprova a confiabilidade do vendedor.
