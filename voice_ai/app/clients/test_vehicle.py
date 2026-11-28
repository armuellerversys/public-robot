import requests

url = "http://192.168.4.8:5001/control"
payload = {
    "command": "set_forward",
    "speed": 200,
    "distance": 3000,
}

response = requests.post(url, data=payload)
print(f"Status Code: {response.status_code}")
print(f"Response: {response.text}")