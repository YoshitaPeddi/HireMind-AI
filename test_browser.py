"""Run with playwright installed and Chrome available. Never uses the practice database."""
import os, tempfile, time, threading
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright


def test_flow():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, sync_playwright() as pw:
        os.environ['DATABASE_URL']='sqlite:///'+str(Path(folder)/'test.sqlite3')
        import server
        host=uvicorn.Server(uvicorn.Config(server.app,host='127.0.0.1',port=18769,log_level='error'))
        t=threading.Thread(target=host.run,daemon=True)
        t.start()
        for _ in range(100):
            if host.started: break
            time.sleep(.05)
        wav=os.getenv('TEST_AUDIO')
        args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+wav+'%noloop'] if wav else []
        browser=pw.chromium.launch(channel='chrome',headless=True,args=args)
        p=browser.new_page()
        p.set_default_timeout(15000)
        p.on('pageerror',lambda e:print(e))
        p.goto('http://127.0.0.1:18769')
        def click(label):
            p.get_by_role('button',name=label).first.click()
        click('Start interview')
        click('Begin practice')
        if wav:
            p.on('console',lambda msg: print(msg.text[:200],flush=True))
            p.on('response',lambda r: print(r.url,r.status,flush=True))
            p.evaluate("window.addEventListener('unhandledrejection',e=>console.log(String(e.reason)));new MutationObserver(()=>console.log(document.querySelector('#error').textContent)).observe(document.querySelector('#error'),{childList:true})")
            click('LiveKit room' if os.getenv('LIVEKIT_URL') else 'Offline Whisper')
            p.wait_for_function("document.getElementById('answer').value.length>1",timeout=30000)
            text=p.input_value('#answer')
            print('Speech:',text,flush=True)
            assert 'dictionary' in text.lower()
        p.fill('#answer','mutable list and immutable tuple example')
        click('Submit answer')
        p.get_by_text('Question 2 of 5').wait_for()
        p.reload()
        click('Resume')
        p.fill('#answer','test')
        click('Submit answer')
        p.get_by_text('Question 3 of 6').wait_for()
        for i in range(4):
            p.get_by_text(f"Question {i+3} of 6").wait_for()
            click('Skip')
        p.get_by_text('Study plan',exact=True).wait_for()
        p.get_by_text('Agent activity',exact=False).first.wait_for()
        click('History')
        click('Report')
        p.get_by_text('Answer review').wait_for()
        click('Overview')
        click('SQL Lab')
        click('Begin practice')
        for n,sql in enumerate(['name from candidates where score>=80 order by name','max(score) from candidates','score,count(*) from candidates group by score order by score desc']):
            p.get_by_text(f'Question {n+1} of 3').wait_for()
            p.fill('#answer','select '+sql)
            click('Run query')
            p.get_by_text('2/2 datasets passed').wait_for()
            click('Submit answer')
        p.get_by_text('100% average').wait_for()
        p.set_viewport_size({'width':375,'height':800})
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        click('History')
        p.on('dialog',lambda dialog:dialog.accept())
        click('Delete')
        p.wait_for_function('document.querySelectorAll(".entry").length===1')
        click('Overview')
        click('Python Lab')
        click('Begin practice')
        for n,expr in enumerate(['words[::-1]','[x for x in nums if x%2==0]','len(set(nums))']):
            p.get_by_text(f'Question {n+1} of 3').wait_for()
            p.fill('#answer','return '+expr)
            click('Run tests')
            p.get_by_text('3/3 tests passed').wait_for()
            click('Submit answer')
        p.get_by_text('100% average').wait_for()
        click('Profile')
        p.fill('#handle','practice_user')
        p.fill('#pass','temporary-password')
        click('Create account')
        click('practice_user')
        click('Sign out')
        click('Profile')
        p.fill('#handle','practice_user')
        p.fill('#pass','temporary-password')
        click('Sign in')
        click('practice_user')
        p.get_by_text('Progress by track').wait_for()
        click('Overview')
        p.evaluate("""() => {
            window.SpeechRecognition = class {
                start(){setTimeout(()=>{this.onresult({results:[[{transcript:'mutable immutable example'}]]});this.onend()},30)}
                abort(){}
            }
            speechSynthesis.speak = u => setTimeout(()=>u.onend(),100)
        }""")
        click('Start interview')
        click('Begin practice')
        click('Voice interview')
        p.get_by_text('Question 2 of ',exact=False).wait_for()
        click('End voice mode')
        browser.close()
        host.should_exit=True
        t.join(3)
        print('Browser tests passed')

if __name__=='__main__':
    test_flow()
