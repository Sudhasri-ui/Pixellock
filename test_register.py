from app import app
from security import *
import json

with app.test_client() as client:
    payload = {
        'username': 'testuser',
        'email': 'test@gmail.com',
        'password': 'Test1234!'
    }
    response = client.post('/api/register', json=payload)
    print('Status:', response.status_code)
    print('Content-Type:', response.content_type)
    print('Response:', response.data.decode())
