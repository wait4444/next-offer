import urllib.request, urllib.error, json
try:
    req = urllib.request.Request('http://localhost:8000/api/v1/auth/register', method='POST', headers={'Content-Type': 'application/json'}, data=json.dumps({'username': 'testuser2', 'email': 'test2@example.com', 'password': '123'}).encode('utf-8'))
    print(urllib.request.urlopen(req).read().decode('utf-8'))
except urllib.error.HTTPError as e:
    print(e.code)
    print(e.read().decode('utf-8'))
except Exception as e:
    print(e)
