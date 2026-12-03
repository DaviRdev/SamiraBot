import requests

# 1. CONFIGURAÇÕES (COLE SUA CHAVE ENTRE AS ASPAS)
API_KEY = "COLOQUE_SUA_CHAVE_AQUI"
URL_BASE = "http://localhost:3001/api/v1"

# Cabeçalho de autorização exigido pelo AnythingLLM
headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
    "accept": "application/json",
}

# 2. DESCOBRIR O SLUG (NOME INTERNO) DA SAMIRABOT
print("Conectando no AnythingLLM...")
resposta_ws = requests.get(f"{URL_BASE}/workspaces", headers=headers)

if resposta_ws.status_code != 200:
    print("Erro ao conectar! Código:", resposta_ws.status_code)
    print("Detalhes:", resposta_ws.text)
    exit()

workspaces = resposta_ws.json().get("workspaces", [])
if not workspaces:
    print("Nenhum workspace encontrado.")
    exit()

# Pega o primeiro workspace encontrado (SamiraBot)
slug = workspaces[0]["slug"]
print(f"Conectado! Workspace encontrado: {slug}\n")

# 3. ENVIAR UMA PERGUNTA DE TESTE
pergunta = "Oi SamiraBot! Me dê uma dica rápida de GML em 2 linhas."
print("Você:", pergunta)
print("SamiraBot está pensando...\n")

dados = {
    "message": pergunta,
    "mode": "chat",
}

resposta_chat = requests.post(
    f"{URL_BASE}/workspace/{slug}/chat",
    headers=headers,
    json=dados,
    timeout=180,
)

if resposta_chat.status_code == 200:
    texto = resposta_chat.json().get("textResponse", "Sem resposta.")
    print("SamiraBot:", texto)
else:
    print("Erro no chat! Código:", resposta_chat.status_code)
    print("Detalhes:", resposta_chat.text)