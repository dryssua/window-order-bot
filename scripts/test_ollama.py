import requests

response = requests.post(
    "http://dell:11434/api/chat",
    json={
        "model": "qwen2.5:3b",
        "messages": [
            {"role": "user", "content": "Привет!"}
        ],
        "stream": False
    }
)

print(response.json()["message"]["content"])
