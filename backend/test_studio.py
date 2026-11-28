"""Integration checks using actual H.264/AAC input and a new temporary studio."""
import os
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sandbox = tempfile.TemporaryDirectory()
os.environ["CLIPPER_DATA"] = sandbox.name
os.environ["CLIPPER_TRANSCRIBE"] = "0"
from . import media
from .app import app


class StudioTest(unittest.TestCase):
    def test_media_workflow(self):
        source=Path(sandbox.name)/"fixture.mp4"
        media.command([media.FFMPEG,"-v","error","-f","lavfi","-i","testsrc2=size=96x64:rate=6",
                       "-f","lavfi","-i","sine=frequency=440","-t","2","-c:v","libx264","-c:a","aac",source])
        with TestClient(app) as client:
            self.assertTrue(client.get("/health").json()["ok"])
            self.assertEqual(client.post("/api/projects",json={"sourceUrl":"missing"}).status_code,404)
            with source.open("rb") as f:
                upload=client.post("/api/uploads",files={"file":("fixture.mp4",f,"video/mp4")})
            self.assertEqual(upload.status_code,200,upload.text)
            payload={"sourceUrl":"fixture.mp4","uploadId":upload.json()["uploadId"],"captionPresetId":"none",
                     "layoutMode":"fit","aspectRatio":"9:16","targetClipCount":12}
            created=client.post("/api/projects",json=payload)
            self.assertEqual(created.status_code,200,created.text)
            pid=created.json()["project"]["id"]
            def wait(path,field,done):
                for _ in range(300):
                    data=client.get(path).json()
                    item=data.get(field,data)
                    if item["status"] in done:
                        return item
                    time.sleep(.3)
                self.fail("Timed out waiting for "+path)
            project=wait("/api/projects/"+pid,"project",{"completed","failed"})
            self.assertEqual(project["status"],"completed",project["statusMessage"])
            clip=project["clips"][0]
            self.assertIn("completed",client.get(f"/api/projects/{pid}/events").text)
            preview=client.get(clip["videoUrl"])
            self.assertEqual(preview.status_code,200)
            path="/api/clips/"+clip["id"]
            self.assertEqual(client.patch(path,json={"sourceEndSec":1000}).status_code,422)
            self.assertEqual(client.patch(path,json={"title":"Edited clip","sourceEndSec":1.5}).status_code,200)
            self.assertEqual(client.get(path).json()["clip"]["title"],"Edited clip")
            for q,expected in [("1080p",(1080,1920)),("2k",(1440,2560))]:
                queued=client.post(path+"/export",json={"quality":q}).json()
                ready=wait("/api/exports/"+queued["jobId"],"",{"ready","failed"})
                self.assertEqual(ready["status"],"ready",ready)
                out=Path(sandbox.name)/(q+".mp4")
                out.write_bytes(client.get(ready["downloadUrl"]).content)
                meta=media.inspect(out)
                self.assertEqual((meta["width"],meta["height"]),expected)
                self.assertTrue(meta["audio"])
                self.assertAlmostEqual(meta["duration"],1.5,delta=.25)
                media.command([media.FFMPEG,"-v","error","-xerror","-i",out,"-f","null","-"])
            self.assertEqual(client.delete("/api/projects/"+pid).status_code,200)
            self.assertEqual(client.get(path).status_code,404)

    def test_range_count(self):
        import numpy as np
        signal=np.ones(720)
        chosen=media.ranked_ranges(0,720,12,"auto",[],(signal,signal),"")
        self.assertEqual(len(chosen),12)
        ordered=sorted(chosen,key=lambda r:r[1])
        self.assertTrue(all(a[2]<=b[1]+.001 for a,b in zip(ordered,ordered[1:])))
