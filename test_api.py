
import requests

url = "http://127.0.0.1:5000/api/articles"

data = {
    "title": "10 Online Business Ideas",
    "category": "Online Business",
    "content": "This article explains 10 online business ideas for beginners.",
    "image": "online-business.jpg"
}

response = requests.post(url, json=data)

print("Status Code:", response.status_code)
print("Response:", response.json())
