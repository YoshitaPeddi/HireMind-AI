import threading
import time
import webbrowser
import uvicorn
import server

def serve(open_browser=True):
    runner=uvicorn.Server(uvicorn.Config(server.app,host='127.0.0.1',port=8765))
    def open_when_ready():
        for _ in range(200):
            if runner.started:
                webbrowser.open('http://127.0.0.1:8765')
                return
            time.sleep(.1)
    if open_browser:
        threading.Thread(target=open_when_ready,daemon=True).start()
    runner.run()
