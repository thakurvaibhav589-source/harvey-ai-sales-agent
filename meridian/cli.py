"""Local dashboard launcher for the independent Meridian application."""
import argparse
import threading
import uvicorn
import webbrowser

def main():
    parser=argparse.ArgumentParser(prog="meridian",description="Run the Meridian local AI Sales Intelligence dashboard")
    parser.add_argument("--host",default="127.0.0.1");parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--no-browser",action="store_true",help="Start without opening a browser window")
    args=parser.parse_args()
    if args.host not in {"127.0.0.1","localhost","::1"}:parser.error("Meridian only listens on localhost.")
    print(f"Meridian is starting at http://{args.host}:{args.port}")
    if not args.no_browser:threading.Timer(1.2,webbrowser.open_new_tab,args=(f"http://{args.host}:{args.port}/",)).start()
    uvicorn.run("meridian.main:app",host=args.host,port=args.port,log_level="info",proxy_headers=False,server_header=False)

if __name__=="__main__":main()
