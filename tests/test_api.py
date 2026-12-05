from fastapi.testclient import TestClient

def test_api(tmp_path,monkeypatch):
    monkeypatch.setenv('SHORTSAI_STORAGE',str(tmp_path))
    from backend.main import app
    with TestClient(app) as c:
        assert c.get('/').status_code==200
        health=c.get('/api/health').json()
        assert health['selection']=='heuristic' and 'ollama' not in health
        assert c.get('/api/jobs').json()==[]
        assert c.post('/api/jobs',files={'video':('test.mp4',b'notvideo')}).status_code==400
        assert c.get('/api/jobs/bad').status_code==404
