from fastapi import FastAPI

app = FastAPI(title='NovaSRE ML API')

@app.get('/health')
def health():
    return {'status': 'ok'}

# TODO: Expose prediction endpoints for Isolation Forest and LSTM.
