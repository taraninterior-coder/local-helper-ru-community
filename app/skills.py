"""Small, data-only shortcuts. Never dispatch model output or execute imported text."""
import json,re,math
from datetime import datetime
def run(q,root):
    text=q.strip(' ?!.,').lower().replace('ё','е')
    if text in ('какой сегодня день недели','какой день недели'):
        return ['Понедельник','Вторник','Среда','Четверг','Пятница','Суббота','Воскресенье'][datetime.now().weekday()]+'.'
    m=re.fullmatch(r'(?:посчитай |сколько будет )?([0-9]{1,9}) (плюс|минус|умножить на|разделить на) ([0-9]{1,9})',text)
    if m:
        a,b=int(m[1]),int(m[3])
        if m[2]=='разделить на':return f'{a/b:.6g}' if b else 'Делить на ноль нельзя.'
        return str({'плюс':a+b,'минус':a-b,'умножить на':a*b}[m[2]])
    if text.startswith('подсказка '):
        p=root/'cards.json'
        if p.is_file() and p.stat().st_size<32768 and not p.is_symlink():
            try:
                cards=json.loads(p.read_text(encoding='utf-8-sig'))
                if isinstance(cards,dict):
                    value=cards.get(text.removeprefix("подсказка "))
                    if isinstance(value,str):return value[:320]
            except (OSError,ValueError):return 'Проверьте файл карточек.'
        return 'Такой карточки пока нет.'
