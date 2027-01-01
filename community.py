"""Private preview of Jarvis Local RU Community, 0.1.0."""
import argparse
import http.client
import json
import os
import sqlite3
import sys
from pathlib import Path
from datetime import datetime
from app.memory16 import Memory
from app.tasks17 import Tasks, plain
from app.skills import run as skill
VERSION="0.1.0-preview"
HELP="""Команды (на русском):
  запомни цвет синий / вспомни синий / забудь синий
  план на сегодня прочитать книгу / сводка
  напомни через минуту купить хлеб / мои напоминания
  создай документ покупки / прочитай документ покупки / добавь в документ покупки
  мои файлы / 20 плюс 60 / который час
  /help /exit
Изменения записей и документов требуют явного «да»."""
def data_root():
    if os.name=="nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "JarvisCommunity"
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home()/".local/share"))) / "jarvis-community"
def sanitized(s):
    return "".join(c for c in str(s) if c.isprintable() or c in "\n\t")
def verify_root(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    plain(root)
    if not root.is_dir():
        raise ValueError("Папка данных недоступна.")
    for name in ("notes.sqlite3","reminders17.sqlite3","Documents17","cards.json"):
        p=root/name
        if p.exists() or p.is_symlink():
            st=plain(p)
            if p.is_file() and st.st_nlink!=1: raise ValueError("Жёсткие ссылки запрещены.")
def model_reply(q,port=11434):
    # Only direct TCP to loopback; no proxy, redirects, file tools or automatic commands.
    msg={"model":"qwen3.5:2b","stream":False,"messages":[{"role":"system","content":"Отвечай кратко и по-русски."},{"role":"user","content":q}]}
    con=http.client.HTTPConnection("127.0.0.1",port,timeout=30)
    try:
        con.request("POST","/api/chat",json.dumps(msg).encode("utf-8"),{"Content-Type":"application/json"})
        r=con.getresponse()
        if r.status!=200: raise ValueError("Модель недоступна.")
        raw=r.read(1024*1024+1)
        if len(raw)>1024*1024: raise ValueError("Ответ слишком большой.")
        obj=json.loads(raw); out=obj.get("message",{}).get("content","")
        if not isinstance(out,str) or not out: raise ValueError("Пустой ответ.")
        return sanitized(out)[:6000]
    finally:con.close()
class Assistant:
    def __init__(self,root,model=False,port=11434,now=datetime.now):
        verify_root(root)
        self.root=root; self.now=now; self.history=[]
        self.memory=Memory(root/"notes.sqlite3",now)
        self.tasks=Tasks(root,now);self.model=model;self.port=port
    def close(self):
        self.tasks.close();self.memory.db.close()
    def dispatch(self,query,confirm,ask):
        query=sanitized(query).strip()
        if not query: return ""
        if len(query)>2000:return "Запрос слишком длинный."
        if query in ("/help","помощь"):return HELP
        if query.lower().strip(" ?!.") in ("который час","сколько времени","время"):
            return "Сейчас "+self.now().strftime("%H:%M")
        # Only user's explicit input reaches these command handlers.
        for handler in (lambda:self.tasks.handle(query,confirm,ask),
                        lambda:self.memory.handle(query,self.history,confirm),
                        lambda:skill(query,self.root)):
            try:result=handler()
            except (OSError,ValueError,sqlite3.Error):return "Не удалось выполнить локальную команду."
            if result is not None:return sanitized(result)
        if self.model:
            try:return model_reply(query,self.port)
            except (OSError,ValueError,TypeError,AttributeError,http.client.HTTPException):
                return "Локальная модель недоступна; встроенные команды продолжают работать."
        return "Неизвестная команда. Введите /help или запустите с --local-model."
def main(argv=None):
    p=argparse.ArgumentParser(description="Джарвис Community — локальный текстовый помощник")
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("--data-dir",type=Path,default=data_root())
    p.add_argument("--local-model",action="store_true",help="Разрешить запросы к установленной локальной Ollama")
    p.add_argument("--port",type=int,default=11434)
    args=p.parse_args(argv)
    if not 1<=args.port<=65535:p.error("Неверный порт.")
    if args.local_model and input("Локальная Ollama настроена без облачных функций? (да/нет): ").strip().lower()!="да":
        print("Модель отключена.");args.local_model=False
    a=Assistant(args.data_dir, args.local_model,args.port)
    def confirm(prompt):
        return input(sanitized(prompt)+" [да/нет] ").strip().lower()=="да"
    try:
        print("Джарвис Community",VERSION,"— /help")
        a.tasks.poll(a.tasks.db);a.tasks.start()
        while True:
            try:q=input("Вы > ")
            except EOFError:break
            if q.strip().lower() in ("/exit","выход","выключись"):break
            result=a.dispatch(q,confirm,lambda m:input(sanitized(m)+" "))
            if result:print("Джарвис:",result)
    except KeyboardInterrupt:print("\nДо свидания.")
    finally:a.close()
    return 0
if __name__=="__main__":sys.exit(main())
