import os,re,sqlite3,threading,queue,stat
from pathlib import Path
from datetime import datetime,timedelta
NUM=dict(zip('ноль один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать'.split(),range(20)))
NUM.update(одну=1,одна=1,две=2,двадцать=20,тридцать=30,сорок=40,пятьдесят=50)
def number(s):
    if re.fullmatch('[0-9]{1,6}',s):return int(s)
    parts=s.split()
    if len(parts)==1:return NUM.get(s,-1)
    if len(parts)==2 and NUM.get(parts[0]) in (0,20,30,40,50) and 1<=NUM.get(parts[1],-1)<=9:return NUM[parts[0]]+NUM[parts[1]]
    return -1
def parse(s,now):
    s=s.lower().strip(' ,.')
    m=re.fullmatch(r'через (?:(.{1,24}?) )?(секунд(?:у|ы)?|минут(?:у|ы)?|час(?:а|ов)?|полчаса)[, ]+(.+)',s)
    if m:
        n=number(m[1]) if m[1] else 1
        sec=n*(1800 if m[2]=='полчаса' else 3600 if m[2].startswith('час') else 60 if m[2].startswith('мин') else 1)
        if not 1<=sec<=604800:raise ValueError('Укажи срок от секунды до семи дней.')
        return now+timedelta(seconds=sec),m[3]
    m=re.fullmatch(r'(?:(сегодня|завтра|послезавтра) )?в (.+)',s)
    if not m:raise ValueError('Пример. Напомни через минуту проверить почту.')
    a=m[2].replace(':',' ').replace(',',' ').split()
    def take():
        if not a:return -1
        x=number(a.pop(0))
        if a and x in (0,20,30,40,50) and 1<=number(a[0])<=9 and not a[0].isdigit():x+=number(a.pop(0))
        return x
    h=take()
    if a and a[0] in ('час','часа','часов'):a.pop(0)
    minute=take() if a and number(a[0])>=0 else 0
    if a and a[0] in ('минут','минуты','минуту'):a.pop(0)
    if a and a[0] in ('утра','вечера','дня','ночи'):
        period=a.pop(0)
        if not 1<=h<=12:raise ValueError('Уточни время.')
        h=h%12+(12 if period in ('вечера','дня') else 0)
    if not a or not 0<=h<24 or not 0<=minute<60:raise ValueError('Уточни время и дело.')
    dt=now.replace(hour=h,minute=minute,second=0,microsecond=0)+timedelta(days={None:0,'сегодня':0,'завтра':1,'послезавтра':2}[m[1]])
    if dt<=now:raise ValueError('Это время уже прошло. Уточни день.')
    return dt,' '.join(a)
def plain(p):
    st=p.lstat()
    if getattr(st,'st_file_attributes',0)&1024 or p.is_symlink():raise ValueError('Ссылки запрещены.')
    return st
def name(s):
    s=' '.join(s.split()).lower().removesuffix('.txt')
    if not re.fullmatch(r'[а-яёa-z0-9][а-яёa-z0-9 _-]{0,59}',s) or re.fullmatch('con|aux|nul|prn|com[0-9]|lpt[0-9]',s):
        raise ValueError('Назови файл простыми словами без пути.')
    return s+'.txt'
class Tasks:
    def __init__(self,root,now=datetime.now):
        self.dir=root/'Documents17'
        self.dir.mkdir(exist_ok=True)
        self.now=now
        self.path=root/'reminders17.sqlite3'
        self.db=sqlite3.connect(self.path)
        self.db.execute('CREATE TABLE IF NOT EXISTS alarms(id INTEGER PRIMARY KEY AUTOINCREMENT,due REAL,body TEXT, UNIQUE(due,body))')
        self.ready=queue.Queue()
        self.stop=threading.Event()
    def folder(self):
        if not stat.S_ISDIR(plain(self.dir).st_mode):raise ValueError('Папка недоступна.')
        return self.dir
    def file(self,title):
        path=self.folder()/name(title)
        if not path.exists():
            path=next((x for x in self.dir.iterdir() if x.name.lower()==path.name),path)
        st=plain(path)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>65536:raise ValueError('Нужен обычный текстовый файл до 64 КБ.')
        return path
    def poll(self,db):
        for i,ts,b in db.execute('SELECT id,due,body FROM alarms WHERE due<=? ORDER BY due',(self.now().timestamp(),)).fetchall():
            with db:
                if not db.execute('DELETE FROM alarms WHERE id=?',(i,)).rowcount:continue
            print('\nНАПОМИНАНИЕ',datetime.fromtimestamp(ts).strftime('%d.%m %H:%M'),b,flush=True)
            self.ready.put(b)
            if os.name=='nt':
                import winsound
                try:winsound.Beep(770,160)
                except RuntimeError:pass
    def worker(self):
        db=sqlite3.connect(self.path)
        try:
            while not self.stop.wait(.5):
                try:self.poll(db)
                except sqlite3.Error as e:print('Ошибка напоминания',e)
        finally:db.close()
    def start(self):
        self.th=threading.Thread(target=self.worker,daemon=True);self.th.start()
    def close(self):
        self.stop.set()
        if hasattr(self,'th'):self.th.join(2)
        self.db.close()
    def handle(self,q,confirm,ask):
        try:return self.command(' '.join(q.split()).strip(' .?!'),confirm,ask)
        except FileNotFoundError:return 'Файл не найден.'
        except FileExistsError:return 'Файл уже есть. Выбери другое имя.'
        except UnicodeError:return 'Нужен текст в кодировке Ю Ти Эф восемь.'
        except ValueError as e:return str(e)
        except (OSError,sqlite3.Error) as e:
            print(e);return 'Ошибка работы с файлом или базой.'
    def command(self,q,confirm,ask):
        s=q.lower()
        if s in ('открой список команд','список команд','открой команды'):
            return 'Введите /help для списка команд.'
        def get(prompt):
            x=(ask(prompt) or '').strip()
            if x.lower() in ('','отмена','стоп','отбой','не надо'):raise ValueError('Отменено.')
            return x
        if s in ('мои файлы','список файлов','покажи файлы','мои документы'):
            names=sorted(x.stem for x in self.folder().iterdir() if x.suffix.lower()=='.txt' and x.is_file() and not x.is_symlink())
            print(self.dir,*names,sep='\n')
            return ', '.join(names[:5]) if names else 'Файлов нет.'
        if s in ('открой папку документов','открой папку джарвиса','открой папку с файлами'):
            return str(self.folder())
        if s in ('мои напоминания','список напоминаний','покажи напоминания','какие у меня напоминания'):
            entries=[f'Номер {i}. '+datetime.fromtimestamp(ts).strftime('%d %B в %H:%M').replace(datetime.fromtimestamp(ts).strftime('%B'),'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()[datetime.fromtimestamp(ts).month-1])+' '+b for i,ts,b in self.db.execute('SELECT id,due,body FROM alarms ORDER BY due')]
            print(*entries,sep='\n')
            return '. '.join(entries[:3]) if entries else 'Активных напоминаний нет.'
        if s.startswith(('отмени напоминание','удали напоминание','отмени таймер')):
            n=number(re.sub('^(отмени|удали) (напоминание|таймер)( номер)? *','',s))
            row=self.db.execute('SELECT body FROM alarms WHERE id=?',(n,)).fetchone()
            if not row:return 'Уточни номер. Скажи мои напоминания.'
            if not confirm('Отменить напоминание '+row[0]+'?'):return 'Отменено.'
            with self.db:
                if not self.db.execute('DELETE FROM alarms WHERE id=?',(n,)).rowcount:return 'Уже сработало.'
            return 'Напоминание отменено.'
        if s.startswith(('напомни','поставь напоминание','создай напоминание','таймер','поставь таймер')):
            timer='таймер' in s[:15] and not s.startswith('напомни')
            spec=re.sub(r'^(?:напомни(?: мне)?|поставь напоминание|создай напоминание|(?:поставь )?таймер) *(?:на )?','',s)
            if not spec:spec=get('Когда и о чём напомнить?').lower()
            if timer:spec='через '+spec.removeprefix('через ')+' время вышло'
            now=self.now()
            due,body=parse(spec,now)
            if len(body)>240:raise ValueError('Сократи текст напоминания.')
            delay=due-now if spec.startswith('через ') else None
            prompt=spec if delay else ('послезавтра' if spec.startswith('послезавтра') else 'завтра' if spec.startswith('завтра') else 'сегодня')+due.strftime(' в %H:%M ')+body
            if not confirm('Напомнить '+prompt+'?'):return 'Отменено.'
            if delay:due=self.now()+delay
            if due<=self.now():return 'Время уже прошло.'
            with self.db:
                if not self.db.execute('INSERT OR IGNORE INTO alarms(due,body) VALUES (?,?)',(due.timestamp(),body)).rowcount:return 'Уже установлено.'
            print('Срок',due.isoformat(timespec='seconds'))
            return 'Напоминание установлено.'
        m=re.fullmatch(r'(создай|создать|прочитай|прочти|добавь в|допиши в|запиши в) (?:новый )?(?:текстовый )?(?:документ|файл)(?: (.*))?',q,re.I)
        if not m:
            if re.search(r'\b(файл|документ|напоминание|напомнить|таймер)\b',s) and s.startswith(('созд','постав','откр','сохран','запиш','сделай','удали','прочит','добав','напом')):return 'Уточни команду. Пример, создай документ покупки.'
            return None
        op=m[1].lower()
        title=m[2] or ''
        parts=re.split(r' (?:с текстом|текст) |: +',title,maxsplit=1,flags=re.I)
        title=parts[0] or get('Как назвать файл?')
        if op.startswith('проч'):
            text=self.file(title).read_text(encoding='utf-8-sig')
            text=''.join(c if c.isprintable() or c in '\n\t' else ' ' for c in text).strip()
            print(text)
            return (text[:350]+(' Остальное на экране.' if len(text)>350 else '')) or 'Файл пуст.'
        create=op.startswith('созд')
        path=self.folder()/name(title) if create else self.file(title)
        if create and path.exists():return 'Такой файл уже есть.'
        body=parts[1] if len(parts)>1 else get('Что записать?')
        if len(body)>500:raise ValueError('Введи до пятисот знаков за раз.')
        if not confirm(('Создать ' if create else 'Дополнить ')+path.stem+'? '+body):return 'Отменено.'
        self.folder()
        if not create and self.file(title).stat().st_size+len(body.encode('utf-8'))+2>65536:raise ValueError('Максимальный размер файла — 64 КБ.')
        if create:
            with path.open('x',encoding='utf-8') as f:f.write(body+'\n')
        else:
            path=self.file(title)
            with path.open('r+',encoding='utf-8') as f:
                old=f.read()
                f.seek(0,2);f.write(('\n' if old and not old.endswith('\n') else '')+body+'\n')
        print('Файл:',path)
        return 'Записано.'
