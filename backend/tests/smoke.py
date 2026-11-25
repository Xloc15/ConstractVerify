import os
from pathlib import Path
from io import BytesIO
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app

def run():
    os.environ['DEMO_MODE'] = '1'
    client = TestClient(app)
    token = client.post('/api/sessions').json()['token']
    sample = Path(__file__).resolve().parents[2] / 'demo' / 'sample_contract.png'
    response = client.post(f'/api/sessions/{token}/upload', files={'file':('sample_contract.png',sample.read_bytes(),'image/png')})
    assert response.status_code == 200, response.text
    assert len(response.json()['pages']) == 1
    response = client.post(f'/api/sessions/{token}/extract')
    assert response.status_code == 200, response.text
    loan = response.json()
    response = client.put(f'/api/sessions/{token}/confirm', json=loan)
    assert response.status_code == 200, response.text
    response = client.post(f'/api/sessions/{token}/report')
    assert response.status_code == 200, response.text
    report = response.json()
    assert report['conclusion'] == 'insufficient_basis'
    assert report['calculation']['status'] == 'ok'
    assert report['input_hash']
    assert not any(f['type'] == 'legal_risk' for f in report['findings'])
    wrong = BytesIO()
    Image.new('RGB',(1000,1300),'white').save(wrong,format='PNG')
    other = client.post('/api/sessions').json()['token']
    assert client.post(f'/api/sessions/{other}/upload', files={'file':('wrong.png',wrong.getvalue(),'image/png')}).status_code == 200
    assert client.post(f'/api/sessions/{other}/extract').status_code == 502
    assert client.delete(f'/api/sessions/{token}').status_code == 200
    assert client.post(f'/api/sessions/{token}/report').status_code == 404
    print('Smoke API passed: upload -> extract -> confirm -> calculate -> report -> delete')

if __name__ == '__main__':
    run()
