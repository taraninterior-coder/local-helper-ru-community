"""Local explicit memory and plans. No network or AI tool calls."""
import sqlite3,re
from datetime import datetime,timedelta

def key(s):
    return ' '.join(re.findall('[а-яa-z0-9]+',s.lower().replace('ё','е')))

styles={'кратко':'Отвечай одним или двумя короткими предложениями без шуток.',
        'подробно':'Объясняй пошагово, до пяти предложений без шуток.',
        'обычно':'Достаточно двух-трёх предложений, допустима лёгкая ирония.'}
actions={'открой блокнот','открой калькулятор','громче','тише','сделай громче','сделай тише'}

class Memory:
    def __init__(self,path,now=datetime.now):
        self.now=now
        self.db=sqlite3.connect(path)
        self.db.execute('PRAGMA secure_delete=ON')
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT,body TEXT,k TEXT UNIQUE,day TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
        """)
        try:
            self.db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(words)')
            self.fts=True
            with self.db:
                self.db.execute('DELETE FROM search WHERE rowid NOT IN (SELECT id FROM notes)')
                self.db.execute('INSERT INTO search(rowid,words) SELECT id,k FROM notes WHERE id NOT IN (SELECT rowid FROM search)')
        except sqlite3.OperationalError as ex:
            if 'no such module' not in str(ex):raise
            self.fts=False
    def style(self):
        r=self.db.execute("SELECT v FROM settings WHERE k='style'").fetchone()
        return styles.get(r[0] if r else '',styles['кратко'])
    def find(self,s):
        terms=key(s).split()[:10]
        if not terms:return []
        if self.fts:
            return self.db.execute("SELECT id,body FROM notes WHERE id IN (SELECT rowid FROM search WHERE search MATCH ?) ORDER BY id DESC",(' AND '.join(t+'*' for t in terms),)).fetchall()
        return [(i,b) for i,b,k in self.db.execute('SELECT id,body,k FROM notes ORDER BY id DESC') if all(any(w.startswith(t) for w in k.split()) for t in terms)]
    def show(self,rows):
        if not rows:return 'Записей нет.'
        for i,b in rows:print(f'  {i}. {b}',self.db.execute('SELECT day FROM notes WHERE id=?',(i,)).fetchone()[0])
        return '. '.join(b.rstrip('.') for i,b in rows[:3])+('. Остальное в окне.' if len(rows)>3 else '.')
    def digest(self):
        n=self.now()
        print('Системное время ПК',n.astimezone().isoformat(timespec='minutes'))
        rows=self.db.execute('SELECT id,body FROM notes WHERE day=? ORDER BY id',(n.date().isoformat(),)).fetchall()
        return 'Сегодня '+['понедельник','вторник','среда','четверг','пятница','суббота','воскресенье'][n.weekday()]+'. '+('Планы на сегодня. '+self.show(rows) if rows else 'На сегодня нет записанных планов.')
    def handle(self,q,history,confirm):
        s=key(q)
        if s in actions:
            return 'Управление ПК в Community отключено.'
        if s in ('утренняя сводка','сводка','планы на сегодня','какие планы на сегодня'):
            return self.digest()
        if s in ('прочитай сводку','озвучь сводку'):return self.digest()
        if s in ('что ты помнишь','что ты запомнил','мои записи','покажи память'):
            return self.show(self.db.execute('SELECT id,body FROM notes ORDER BY id DESC').fetchall())
        if s in ('очисти диалог','новый диалог'):
            history.clear()
            return 'Диалог очищен. Записи сохранены.'
        if s in ('отмена','стоп','отбой','подтверждаю','да','нет'):return 'Нет ожидающих действий.'
        if s in ('отвечай короче','говори короче','отвечай кратко','короче'):s='режим кратко'
        if s.startswith('режим '):
            v=s[6:]
            if v not in styles:return 'Доступны режимы кратко, подробно или обычно.'
            with self.db:self.db.execute("INSERT OR REPLACE INTO settings VALUES ('style',?)",(v,))
            return 'Режим '+v+'.'
        q=re.sub(r'^плана (сегодня|завтра) ',r'план на \1 ',q.lower())
        q=re.sub(r'^вспомнит ','вспомни ',q)
        q=re.sub(r'^забыть ','забудь ',q)
        match=re.fullmatch(r'(запомни|план на сегодня|план на завтра|найди в памяти|вспомни|забудь)(?:[\s,:]+(.*))?',q.lower().strip())
        if not match:return None
        op,body=match.groups()
        body=(body or '').strip(' ,.!?')
        if not key(body) or len(body)>240:return 'Назовите короткую запись после команды.'
        if op in ('вспомни','найди в памяти'):
            rows=self.find(body)
            if not rows and body in ('свет','цвет'):
                other='цвет' if body=='свет' else 'свет'
                alt=self.find(other)
                if alt:return 'Похожее слово, '+other+'. '+self.show(alt)
            return self.show(rows)
        if op=='забудь':
            number=re.fullmatch(r'номер ([0-9]{1,9})',body)
            rows=self.db.execute('SELECT id,body FROM notes WHERE id=?',(int(number[1]),)).fetchall() if number else self.find(body)
            if not number:
                rows=[(i,b) for i,b in rows if set(key(body).split())<=set(key(b).split())]
            if not rows:return 'Совпадений нет.'
            if len(rows)!=1:return 'Несколько совпадений. Уточните слова записи.'
            i,b=rows[0]
            if not confirm('Удалить запись? '+b):return 'Отменено.'
            with self.db:
                if self.fts:self.db.execute('DELETE FROM search WHERE rowid=?',(i,))
                self.db.execute('DELETE FROM notes WHERE id=?',(i,))
            history.clear()
            return 'Запись удалена.'
        if re.search(r'парол|секрет|токен|пин код|номер карт|код подтверждения|ключ api',key(body)):
            return 'Не храните здесь секретные данные.'
        day=''
        if op!='запомни':
            day=(self.now().date()+timedelta(days=int(op.endswith('завтра')))).isoformat()
            print('Дата плана',day)
        k=key(body)+(' '+key(day) if day else '')
        if self.db.execute('SELECT 1 FROM notes WHERE k=?',(k,)).fetchone():return 'Уже записано.'
        if not confirm(('Записать? ' if not day else op+'? ')+body):return 'Отменено.'
        with self.db:
            i=self.db.execute('INSERT INTO notes(body,k,day) VALUES(?,?,?)',(body,k,day)).lastrowid
            if self.fts:self.db.execute('INSERT INTO search(rowid,words) VALUES(?,?)',(i,k))
        return 'Записано.'
