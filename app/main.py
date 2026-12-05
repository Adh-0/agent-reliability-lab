from fastapi import FastAPI

app = FastAPI(title="Agent Reliability Lab")

@app.get("/health")
def health_check():
    return {"status": "healthy"}
