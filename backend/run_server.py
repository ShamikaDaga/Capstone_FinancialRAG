import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    import uvicorn
    # Starts the backend on port 8000.
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
