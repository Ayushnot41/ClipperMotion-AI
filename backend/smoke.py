"""Run from the repository root: python -m backend.smoke OUTPUT_DIR [--speech]."""
import argparse
import os
import time
from pathlib import Path


def wait(get,terminal):
    deadline=time.monotonic()+900
    while time.monotonic()<deadline:
        state=get()
        if state["status"] in terminal:
            assert state["status"]!="failed",state.get("statusMessage",state)
            return state
        time.sleep(.2)
    raise TimeoutError("Media job exceeded the smoke test deadline.")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--speech",action="store_true",help="Transcribe an espeak-generated spoken fixture.")
    args=parser.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    import tempfile
    import json
    import subprocess
    with tempfile.TemporaryDirectory() as dbdir:
        os.environ["CLIPPER_DATA"]=dbdir
        from .app import app
        from .media import command, FFMPEG, FFPROBE
        from fastapi.testclient import TestClient
        video=Path(dbdir)/"source.mp4"
        inputs=["-f","lavfi","-i","testsrc2=s=640x360:r=24"]
        if args.speech:
            wav=Path(dbdir)/"voice.wav"
            subprocess.run(["espeak","-s","150","-w",str(wav),"Watch the blue car. It makes the final turn and wins the race."],check=True)
            inputs.extend(["-i",wav,"-shortest"])
        command([FFMPEG,"-y","-loglevel","error",*inputs,"-t","8","-c:v","libx264","-pix_fmt","yuv420p",video])
        with TestClient(app) as api:
            def request(method,url,**kw):
                res=api.request(method,url,**kw)
                assert res.is_success,(url,res.text[:1800])
                return res
            assert api.get("/api/projects").status_code==401
            request("POST","/api/auth/local")
            with video.open("rb") as f:
                upload=request("POST","/api/uploads",files={"file":("race.mp4",f,"video/mp4")}).json()
            cfg=dict(platform="upload",uploadId=upload["uploadId"],sourceUrl="race.mp4",
                     title="Race highlights",exportQuality="1080p",layoutMode="fit")
            p=request("POST","/api/projects",json=cfg,headers={"Idempotency-Key":"fixture"}).json()["project"]
            assert request("POST","/api/projects",json=cfg,headers={"Idempotency-Key":"fixture"}).json()["project"]["id"]==p["id"]
            p=wait(lambda:request("GET","/api/projects/"+p["id"]).json()["project"],{"completed","failed"})
            assert p["renderedCount"]==1,p["statusMessage"]
            clip=p["clips"][0]
            if args.speech:
                assert len(clip["transcript"])>=3,clip
            url="/api/clips/"+clip["id"]
            overlay={"id":"finish","label":"Finish","kind":"hook_banner","text":"FINAL LAP","xPercent":50,
                     "yPercent":23,"startSec":0,"endSec":2,"accentColor":"#FFD347"}
            delta={"title":"Final lap","overlays":[overlay]}
            if not args.speech:
                # Exercise a creator-supplied timed caption on a video with no speech.
                delta["transcript"]=[{"id":"w1","text":"Final","startSec":.1,"endSec":.9},
                                     {"id":"w2","text":"lap","startSec":.9,"endSec":1.6}]
            changed=request("PATCH",url,json=delta).json()["clip"]
            assert changed["revision"]==2
            for quality in ("1080p","2k"):
                job=request("POST",url+"/export",json={"quality":quality}).json()
                result=wait(lambda:request("GET","/api/exports/"+job["jobId"]).json(),{"ready","failed"})
                data=request("GET","/api/exports/"+job["jobId"]+"/download").content
                path=out/f"ClipperMotion-{quality}.mp4"
                path.write_bytes(data)
                assert request("GET","/api/exports/"+job["jobId"]+"/download",headers={"Range":"bytes=0-99"}).status_code==206
                command([FFMPEG,"-v","error","-xerror","-i",path,"-map","0:v","-map","0:a","-f","null","-"])
                probe=json.loads(command([FFPROBE,"-v","error","-show_streams","-of","json",path]))
                v,a=probe["streams"][:2]
                expected=(1080,1920) if quality=="1080p" else (1440,2560)
                assert (v["width"],v["height"])==expected and v["codec_name"]=="h264" and a["codec_name"]=="aac"
                print(f"{path}: {expected}, H.264/AAC, {len(data)} bytes, decoded through EOF",flush=True)
            xml=request("POST",url+"/export",json={"format":"xml"}).json()
            wait(lambda:request("GET","/api/exports/"+xml["jobId"]).json(),{"ready","failed"})
            import xml.etree.ElementTree as ET
            tree=ET.fromstring(request("GET","/api/exports/"+xml["jobId"]+"/download").content)
            assert tree.find(".//asset-clip") is not None
            assert request("GET",f"/api/projects/{p['id']}/events").text.startswith("data: ")
            request("POST","/api/auth/logout")
            assert api.get("/api/exports/"+job["jobId"]+"/download").status_code==401


if __name__=="__main__":
    main()

