import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QPA_PLATFORMTHEME', '')
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from reminica.core.process import Process
from reminica.core.export_queue import ExportQueue
from reminica.core.preview import Preview
from reminica.core.media import probe
from reminica.models.preset import Preset


class AsyncTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QCoreApplication.instance() or QCoreApplication([])
        cls.tmp=tempfile.TemporaryDirectory(prefix='reminica-async-')
        cls.root=Path(cls.tmp.name)
        os.environ['XDG_CACHE_HOME']=str(cls.root/'cache')
        source=cls.root/'source.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x480:rate=30',
            '-t','4','-c:v','libx264','-threads','2',str(source)],check=True,timeout=30)
        cls.media=probe(source)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def wait_for(self, predicate, timeout=15):
        end=time.monotonic()+timeout
        while not predicate() and time.monotonic()<end:
            loop=QEventLoop()
            QTimer.singleShot(15,loop.quit)
            loop.exec()
        self.assertTrue(predicate(),'Asynchronous operation did not finish in time')

    def test_failed_process_start(self):
        process=Process()
        results=[]
        process.done.connect(lambda *args:results.append(args))
        process.start('/nonexistent/reminica-test-binary',[])
        self.wait_for(lambda:bool(results))
        self.assertFalse(results[0][0])
        self.assertTrue(process.settled)

    def test_queue_progress_publish_and_collision(self):
        queue=ExportQueue()
        output=self.root/'queue-output.mp4'
        queue.add(self.media,Preset(),output)
        fractions=[]
        queue.changed.connect(lambda:fractions.append(queue.jobs[0].fraction))
        queue.start()
        self.wait_for(lambda:queue.jobs[0].state in ('Complete','Failed'))
        self.assertEqual(queue.jobs[0].state,'Complete',queue.jobs[0].error)
        self.assertEqual(probe(output).width,480)
        self.assertIn(1,fractions)
        self.assertFalse(list(self.root.glob('*.partial.*')))
        with self.assertRaises(ValueError):
            queue.add(self.media,Preset(),output)
        with self.assertRaises(ValueError):
            queue.add(self.media,Preset(),Path(self.media.path))

    def test_cancel_and_retry(self):
        queue=ExportQueue()
        output=self.root/'cancel-output.mp4'
        queue.add(self.media,Preset().copy(width=1280,height=720,aspect='16:9',encoder_preset='slow'),output)
        queue.add(self.media,Preset(),self.root/'cancel-second.mp4')
        queue.start()
        QTimer.singleShot(30,queue.cancel)
        self.wait_for(lambda:queue.active is None)
        self.assertEqual(queue.jobs[0].state,'Cancelled')
        self.assertEqual(queue.jobs[1].state,'Cancelled')
        self.assertFalse(output.exists())
        self.assertFalse(list(self.root.glob('.*.partial.*')))
        queue.jobs[0].preset=Preset()
        queue.retry()
        self.wait_for(lambda:all(j.state in ('Complete','Failed') for j in queue.jobs))
        self.assertTrue(all(j.state=='Complete' for j in queue.jobs),str([j.error for j in queue.jobs]))

    def test_destination_appearing_during_encode(self):
        queue=ExportQueue()
        output=self.root/'race.mp4'
        queue.add(self.media,Preset(),output)
        queue.start()
        output.write_bytes(b'created by another app')
        self.wait_for(lambda:queue.active is None)
        self.assertEqual(queue.jobs[0].state,'Failed')
        self.assertEqual(output.read_bytes(),b'created by another app')
        self.assertFalse(list(self.root.glob('.*.partial.*')))

    def test_missing_source_and_invalid_settings(self):
        preview=Preview()
        messages=[]
        preview.status.connect(messages.append)
        missing=self.media.__class__(str(self.root/'removed.mp4'),640,480,30,4,self.media.video,None,self.media.raw)
        preview.schedule(missing,Preset(),0)
        self.wait_for(lambda:bool(messages))
        self.assertIn('removed.mp4',messages[-1])
        preview.close()
        queue=ExportQueue()
        queue.process.cancelled=True
        queue.add(self.media,Preset().copy(codec='h263'),self.root/'invalid.avi')
        queue.start()
        self.wait_for(lambda:queue.active is None)
        self.assertEqual(queue.jobs[0].state,'Failed')

    def test_preview_obsolete_requests_and_cache(self):
        preview=Preview()
        results=[]
        preview.ready.connect(lambda *args:results.append(args))
        preview.schedule(self.media,Preset(),0)
        QTimer.singleShot(500,lambda:preview.schedule(self.media,Preset().copy(fps=10),1))
        self.wait_for(lambda:bool(results))
        self.assertEqual(results[-1][3],1)
        self.assertEqual(probe(results[-1][0]).fps,10)
        self.assertTrue(results[-1][1].startswith(b'\x89PNG'))
        self.assertTrue(results[-1][2].startswith(b'\x89PNG'))
        path=results[-1][0]
        preview.schedule(self.media,Preset().copy(fps=10),1)
        self.wait_for(lambda:len(results)==2)
        self.assertEqual(results[-1][0],path)
        preview.close()
