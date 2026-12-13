"""Two Edge browser contexts use the real WSL server-auth profile."""
import faulthandler
import json
import os
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tests.phase13_linux import sample_wav  # noqa: E402

T=ROOT/"tests"
WSL=["wsl.exe","-d","Ubuntu-24.04","--cd",str(ROOT/".release-build"/"phase14-work"),"--"]
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))


@contextmanager
def native(admin_secret=None):
    directory=subprocess.check_output([*WSL,"mktemp","-d","/tmp/phase14-edge.XXXXXXXX"],text=True).strip()
    if admin_secret:
        home=subprocess.check_output([*WSL,"printenv","HOME"],text=True).strip()
        python=home+"/.local/share/ai-piano-studio-phase14/venv/bin/python"
        subprocess.run([*WSL,python,"tests/phase14_cli_fixture.py",directory],input=admin_secret+"\n",
                       text=True,capture_output=True,check=True,timeout=25)
    base=[*WSL,"env","PIANO_PROFILE=server-auth","PIANO_SERVER_PORT=0","PIANO_AUTH_REGISTER=1",
          "PIANO_STUDIO_DATA="+directory,"bash","scripts/linux_server.sh"]
    name=T/("phase14-admin-server.log" if admin_secret else "phase14-browser-verified-server.log")
    with name.open("wb") as file:
        proc=subprocess.Popen([*base,"run"],stdout=file,stderr=subprocess.STDOUT)
    try:
        goal=time.monotonic()+30
        while time.monotonic()<goal:
            for line in name.read_text("utf-8",errors="replace").splitlines():
                if line.startswith("Studio server-auth http://"):
                    url=line.rsplit(" ",1)[1]
                    try:
                        with OPENER.open(url+"/api/health",timeout=2) as response:
                            assert response.status==200
                        break
                    except OSError:
                        pass
            else:
                if proc.poll() is not None:
                    raise AssertionError(name.read_text(errors="replace"))
                time.sleep(.15)
                continue
            yield url
            return
        raise AssertionError(name.read_text(errors="replace"))
    finally:
        if proc.poll() is None:
            result=subprocess.run([*base,"stop"],capture_output=True,timeout=55)
            assert result.returncode==0, result.stderr
            proc.wait(timeout=15)


def button(page, name):
    return page.get_by_role("button",name=name,exact=True)


def read_pcm(page, timeout=15):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        value=page.evaluate("window.__audioRms()")
        if value>.0001:
            return value
        time.sleep(.025)
    raise AssertionError("No PCM in browser audio probe")


def main(out):
    faulthandler.dump_traceback_later(65, repeat=True)
    # Disposable random passwords exist only inside this test process.
    import secrets
    password=secrets.token_urlsafe(20)
    evidence={}
    errors=[]
    external=[]
    with native() as url, sync_playwright() as driver:
        edge=Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe"
        browser=driver.chromium.launch(executable_path=str(edge))
        contexts=[browser.new_context(viewport={"width":1366,"height":768}) for _ in range(2)]
        pages=[context.new_page() for context in contexts]
        for context in contexts:
            context.set_default_timeout(12000)
            context.add_init_script(path=T/"audio_probe.js")
            context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(url+"/") else
                          (external.append(route.request.url),route.abort()))
        for page in pages:
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(url)
            expect(page.get_by_text("Chế độ khách",exact=True)).to_be_visible()
        a,b=pages
        print('guest ready', flush=True)

        def post(page,path,body=None,status=200):
            account=page.request.get(url+"/api/account/status").json()
            ret=page.request.post(url+"/api/"+path, data=body,
                                  headers={"Origin":url,"X-Studio-Library":"1","X-Studio-CSRF":account["csrf"] or ""})
            assert ret.status==status,(path,ret.status,ret.text())
            return ret.json()

        def signin(page,username):
            expect(page.get_by_role("dialog",name="Đăng nhập")).to_be_visible()
            page.get_by_label("Tên đăng nhập",exact=True).fill(username)
            page.get_by_label("Mật khẩu",exact=True).fill(password)
            button(page,"Vào Studio").click()
            expect(button(page,"Đăng xuất")).to_be_visible(timeout=15000)

        def register(page,username,name):
            button(page,"Đăng ký").click()
            page.get_by_label("Tên hiển thị").fill(name)
            page.get_by_label("Tên đăng nhập",exact=True).fill(username)
            page.get_by_label("Mật khẩu",exact=True).fill(password)
            button(page,"Tạo tài khoản").click()
            signin(page,username)

        a.bring_to_front()
        a.keyboard.down("a")
        evidence["guestPCM"]=read_pcm(a)
        a.keyboard.up("a")
        assert a.request.get(url+"/api/library/songs").status==401
        fixture=T/"phase09-final.mid"
        a.locator(".midi-file").set_input_files(fixture)
        expect(a.get_by_test_id("midi-name")).to_have_text(fixture.name)
        assert a.request.get(url+"/api/sessions").status==401
        register(a,"edge_alpha","Alpha")
        register(b,"edge_beta","Beta")
        for context in contexts:
            session, = [c for c in context.cookies() if c["name"]=="piano_session"]
            assert session["httpOnly"] and session["sameSite"]=="Strict"
            assert session["path"]=="/" and not session["secure"]
        evidence["cookie"]={"HttpOnly":True,"SameSite":"Strict","Secure":False,"Path":"/"}
        assert a.evaluate("!document.cookie.includes('piano_session')")
        print('two accounts', flush=True)

        midi=post(a,"library/import?name=Alpha-private.mid",fixture.read_bytes())["id"]
        mp3=(T/"phase09-final.mp3").read_bytes()
        audio_a=post(a,"library/import?name=Alpha-private.mp3",mp3)["id"]
        audio_b=post(b,"library/import?name=Beta-original.mp3",mp3)["id"]
        assert audio_a==audio_b and b.request.get(url+"/api/library/assets/"+midi).status==404
        a.locator(".midi-file").set_input_files(fixture)
        expect(a.get_by_test_id("midi-name")).to_have_text(fixture.name)
        long=sample_wav(180)
        long_a=post(a,"library/import?name=Alpha-loop.wav",long)["id"]
        long_b=post(b,"library/import?name=Beta-loop.wav",long)["id"]
        moment=time.monotonic()
        ja=post(a,"ai/jobs",{"source":long_a,"force":True})["id"]
        jb=post(b,"ai/jobs",{"source":long_b,"force":True})["id"]
        a.bring_to_front()
        a.keyboard.down("a")
        evidence["concurrentPCM"]=read_pcm(a)
        observed=[page.request.get(url+"/api/ai/jobs/"+job).json()["state"] for page,job in ((a,ja),(b,jb))]
        assert set(observed).intersection({"queued","preparing","running","decoding","postprocessing"}),observed
        evidence["concurrentStages"]=observed
        a.keyboard.up("a")
        for page,job in ((a,ja),(b,jb)):
            for _ in range(150):
                state=page.request.get(url+"/api/ai/jobs/"+job).json()["state"]
                if state in ("completed","cancelled","failed"):
                    break
                time.sleep(.1)
            assert state=="completed",state
        assert b.request.get(url+"/api/ai/jobs/"+ja+"/midi").status==404
        assert a.request.get(url+"/api/ai/jobs/"+jb+"/result").status==404
        evidence["independentJobs"]=ja!=jb
        evidence["bothJobsSeconds"]=time.monotonic()-moment
        print('two jobs', flush=True)

        button(a,"Audio → MIDI").click()
        a.locator(".ai-studio input[type=file]").set_input_files(T/"phase09-final.wav")
        print("AI upload",flush=True)
        button(a,"Phân tích âm thanh").click()
        expect(button(a,"Chỉnh sửa MIDI")).to_be_enabled(timeout=30000)
        button(a,"B · Nghe MIDI AI").click()
        evidence["aiPCM"]=read_pcm(a)
        print("AI PCM",flush=True)
        button(a,"Chỉnh sửa MIDI").click()
        expect(a.get_by_test_id("arrangement-roll")).to_be_visible()
        button(a,"Tạo bản phối").click()
        button(a,"Thêm nốt").click()
        button(a,"Lưu vào thư viện").click()
        expect(a.get_by_text("Đã lưu bản MIDI mới.",exact=True)).to_be_visible()
        derived=next(x for x in a.request.get(url+"/api/library/songs").json()["items"] if x.get("parentId"))
        assert b.request.get(url+"/api/library/assets/"+derived["id"]).status==404
        print("arrangement saved",flush=True)

        button(a,"Studio").click()
        a.locator(".midi-file").set_input_files(fixture)
        expect(a.get_by_test_id("midi-name")).to_have_text(fixture.name)
        button(a,"Bắt đầu Game").click()
        expect(a.get_by_test_id("practice-result")).to_be_visible(timeout=35000)
        print("game result shown",flush=True)
        rows=[]
        for _ in range(50):
            response=a.request.get(url+"/api/sessions",timeout=3000)
            assert response.ok, response.status
            rows=response.json()
            response.dispose()
            if rows:
                break
            time.sleep(.05)
        assert len(rows)==1,rows
        saved_id=rows[0]["id"]
        assert b.request.get(url+"/api/sessions/"+saved_id).status==404
        assert b.request.get(url+"/api/sessions").json()==[]
        evidence["game"]=saved_id
        print('game saved', flush=True)

        button(a,"Tài khoản").click()
        expect(a.get_by_text("1 lượt luyện",exact=False)).to_be_visible()
        a.screenshot(path=T/"phase14-profile.png",timeout=10000,animations="disabled")
        print('profile visible', flush=True)
        button(a,"Đóng").click()
        extra=contexts[0].new_page()
        extra.goto(url)
        print('second tab', flush=True)
        expect(button(extra,"Đăng xuất")).to_be_visible()
        button(a,"Đăng xuất").click()
        expect(a.get_by_text("Chế độ khách",exact=True)).to_be_visible(timeout=15000)
        expect(extra.get_by_text("Chế độ khách",exact=True)).to_be_visible(timeout=15000)
        assert a.request.get(url+"/api/library/songs").status==401
        expect(button(b,"Đăng xuất")).to_be_visible()
        button(a,"Đăng nhập").click()
        signin(a,"edge_beta")
        rows=a.request.get(url+"/api/library/songs").json()["items"]
        assert {row["title"] for row in rows}=={"Beta-original.mp3","Beta-loop.wav"},rows
        evidence["twoTabsAndSwitch"]=True
        print('switched account', flush=True)
        evidence["audioContexts"]=a.evaluate("window.__audioProbe.contexts.length")
        a.set_viewport_size({"width":380,"height":780})
        assert a.evaluate("document.documentElement.scrollWidth<=innerWidth")
        browser.close()
    assert not external and not errors,(external,errors)
    evidence.update(browserErrors=errors,external=external)
    out.write_text(json.dumps(evidence,indent=2),"utf-8")
    faulthandler.cancel_dump_traceback_later()


if __name__=="__main__":
    main(Path(sys.argv[1]))
