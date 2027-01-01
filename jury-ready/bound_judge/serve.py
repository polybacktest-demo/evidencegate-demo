from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/','/judge.html'): return self.send_error(404)
        data=Path(__file__).with_name('judge.html').read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(data)
if __name__=='__main__':
    HTTPServer(('127.0.0.1',8765),Page).serve_forever()
