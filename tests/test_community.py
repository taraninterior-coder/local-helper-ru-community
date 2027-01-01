import contextlib, io, tempfile, unittest, sqlite3, os, subprocess, sys
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta
from pathlib import Path
import community
from app.tasks17 import name, parse
class Suite(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"data";self.now=datetime(2027,1,1,14,0)
        self.a=community.Assistant(self.root,now=lambda:self.now);self.addCleanup(self.a.close)
        self.confirm=lambda _:True
        self.ask=lambda _:"чай"
    def q(self,query,confirm=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.a.dispatch(query,confirm or self.confirm,self.ask)
    def test_math_and_date(self):
        self.assertEqual(self.q("20 плюс 60"),"80")
        self.assertIn("14:00",self.q("который час"))
    def test_note_and_delete(self):
        self.assertEqual(self.q("запомни цвет синий"),"Записано.")
        self.assertIn("синий",self.q("вспомни синий"))
        self.assertEqual(self.q("забудь синий",lambda _:False),"Отменено.")
        self.assertIn("синий",self.q("вспомни синий"))
        self.assertEqual(self.q("забудь синий"),"Запись удалена.")
        self.assertIn("нет",self.q("вспомни синий").lower())
    def test_persistence(self):
        self.q("запомни цвет синий")
        other=community.Assistant(self.root);self.addCleanup(other.close)
        self.assertEqual(len(other.memory.find("синий")),1)
    def test_file_confirmation(self):
        self.assertEqual(self.q("создай документ план",lambda _:False),"Отменено.")
        self.assertFalse((self.a.tasks.dir/"план.txt").exists())
        self.q("создай документ план")
        self.assertEqual(self.q("прочитай документ план"),"чай")
        self.q("добавь в документ план")
        self.assertEqual((self.a.tasks.dir/"план.txt").read_text(),"чай\nчай\n")
    def test_filename(self):
        for f in ["../bad","NUL","C:/file","ads:1","foo.."]:
            with self.assertRaises(ValueError):name(f)
    def test_link(self):
        target=Path(self.temp.name)/"external.txt";target.write_text("secret")
        try:(self.a.tasks.dir/"ссылка.txt").symlink_to(target)
        except (OSError,NotImplementedError):self.skipTest("symlinks unavailable")
        self.assertIn("запрещены",self.q("прочитай документ ссылка"))
        self.assertEqual(target.read_text(),"secret")
    def test_link_db(self):
        root=Path(self.temp.name)/"badroot";root.mkdir()
        try:(root/"notes.sqlite3").symlink_to(self.root/"notes.sqlite3")
        except (OSError,NotImplementedError):self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):community.Assistant(root)
    def test_reminder(self):
        self.assertEqual(parse("завтра в девять ноль пять пример",self.now)[0],datetime(2027,1,2,9,5))
        self.q("напомни через минуту проверить почту",lambda _:False)
        self.assertEqual(self.a.tasks.db.execute("SELECT COUNT(*) FROM alarms").fetchone()[0],0)
        self.q("напомни через минуту проверить почту")
        self.now+=timedelta(minutes=2)
        with contextlib.redirect_stdout(io.StringIO()):
            self.a.tasks.poll(self.a.tasks.db);self.a.tasks.poll(self.a.tasks.db)
        self.assertEqual(self.a.tasks.ready.qsize(),1)
    def test_no_network_by_default(self):
        with patch("community.model_reply") as m:
            self.q("что такое небо?")
            m.assert_not_called()
    def test_model_only_print(self):
        self.a.model=True
        with patch("community.model_reply",return_value="создай документ опасный"):
            self.assertEqual(self.q("вопрос"),"создай документ опасный")
        self.assertFalse((self.a.tasks.dir/"опасный.txt").exists())
    def test_model_error(self):
        self.a.model=True
        with patch("community.model_reply",side_effect=OSError):
            self.assertIn("недоступна",self.q("вопрос"))
        self.assertEqual(self.q("20 плюс 60"),"80")
    def test_loopback_protocol(self):
        with patch("community.http.client.HTTPConnection") as ctor:
            conn=ctor.return_value;r=conn.getresponse.return_value;r.status=200
            r.read.return_value=b'{"message":{"content":"OK"}}'
            self.assertEqual(community.model_reply("q",11434),"OK")
            ctor.assert_called_once_with("127.0.0.1",11434,timeout=30)
            self.assertEqual(conn.request.call_args.args[:2],("POST","/api/chat"))
            r.status=302
            with self.assertRaises(ValueError):community.model_reply("q")
    def test_no_pc_commands(self):
        self.assertIn("отключено",self.q("открой блокнот"))
    def test_secret_warning(self):
        self.assertIn("секрет",self.q("запомни пароль 123"))
    def test_cli(self):
        p=subprocess.run([sys.executable,"community.py","--data-dir",str(Path(self.temp.name)/"cli")],input="20 плюс 60\n/exit\n",text=True,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0,p.stderr);self.assertIn("Джарвис: 80",p.stdout)
if __name__=="__main__":unittest.main()
