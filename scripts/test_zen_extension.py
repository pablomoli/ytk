#!/usr/bin/env python3
"""End-to-end test of the ytk capture extension in headless Zen.

Run: uv run --no-project --with selenium python scripts/test_zen_extension.py
Uses a fresh temporary profile. Hub traffic is limited to GET /api/ingest/status
and POST /api/ingest with an empty url list; no Ingest countdown may expire.
"""

import json
import os
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

ZEN = "/Applications/Zen.app/Contents/MacOS/zen"
EXTENSION = Path(__file__).resolve().parents[1] / "extension"
VERSION = json.loads((EXTENSION / "manifest.json").read_text())["version"]
XPI = Path.home() / f".ytk/extension/ytk-capture-{VERSION}.xpi"
SHOT = Path.home() / ".ytk/extension/popup-screenshot.png"
UUID = "5f0d2a51-6a6e-4a37-9d7c-0e1f6c0a7b11"
POPUP = f"moz-extension://{UUID}/popup/popup.html"
VIDEO = "https://www.tiktok.com/@deltatrendtrading/video/7391234567890"
VIDEO_Q = VIDEO + "?is_from_webapp=1&sender_device=pc"
FORYOU = "https://www.tiktok.com/foryou"

results = []


def geckodriver():
    # Selenium Manager cannot parse Zen's version, so ask it for the driver alone.
    import subprocess

    import selenium

    sm = Path(selenium.__file__).parent / "webdriver/common/macos/selenium-manager"
    out = json.loads(
        subprocess.run(
            [str(sm), "--driver", "geckodriver", "--output", "json"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    return out["result"]["driver_path"]


def check(name, ok, evidence=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  [{evidence}]", flush=True)


def js(d, body, *args):
    # body is an async function body; it returns its value through the callback.
    return d.execute_async_script(
        "const done = arguments[arguments.length-1]; const args = [].slice.call(arguments,0,-1);"
        "(async () => { " + body + " })().then(done, e => done({__error: String(e)}));",
        *args,
    )


def storage(d):
    return js(d, "return await browser.storage.local.get(null);")


def state(d):
    return storage(d).get("ytkCapture")


def send(d, msg):
    return js(d, "return await browser.runtime.sendMessage(args[0]);", msg)


def dispatch(d, action):
    return send(d, {"kind": "dispatch", "action": action})


def urls(d, basket):
    return [i["url"] for i in state(d)["baskets"].get(basket, [])]


def wait(fn, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(0.1)
    return None


def wait_tab(d, part):
    # A new tab reports about:blank until its navigation commits.
    query = (
        "const [t] = await browser.tabs.query({active: true, currentWindow: true}); return t.url;"
    )
    return wait(lambda: part in js(d, query), timeout=20)


def notice(d):
    return d.find_element(By.ID, "notice").text


def btn(d, i):
    return d.find_element(By.ID, i)


def ui_rows(d):
    return [e.text for e in d.find_elements(By.CSS_SELECTOR, "#items .row-title")]


def open_popup(d):
    # WebDriver refuses moz-extension:// navigation; open the tab from chrome context.
    before = set(d.window_handles)
    d.set_context("chrome")
    d.execute_script("gBrowser.selectedTab = gBrowser.addTrustedTab(arguments[0]);", POPUP)
    d.set_context("content")
    new = wait(lambda: set(d.window_handles) - before)
    d.switch_to.window(next(iter(new)))
    wait(lambda: d.find_element(By.ID, "basket").find_elements(By.TAG_NAME, "option"))
    return d.current_window_handle


def combo(d, key):
    d.execute_script("document.activeElement.blur()")  # focus leaves the name input
    ActionChains(d).key_down(key).send_keys("z").key_up(key).perform()


def type_and_click(d, name, control):
    field = btn(d, "name")
    field.clear()
    field.send_keys(name)
    btn(d, control).click()


def main():
    opts = Options()
    opts.binary_location = ZEN
    opts.add_argument("-headless")
    opts.add_argument("-no-remote")  # never hand off to the owner's running Zen
    opts.set_preference("xpinstall.signatures.required", False)
    opts.set_preference("extensions.webextensions.uuids", json.dumps({"capture@ytk.local": UUID}))
    opts.set_preference("dom.events.testing.asyncClipboard", True)
    opts.page_load_strategy = "none"
    d = None
    try:
        d = webdriver.Firefox(
            options=opts,
            service=Service(
                geckodriver(),
                env={**os.environ, "MOZ_NO_REMOTE": "1", "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"},
            ),
        )
        d.set_page_load_timeout(20)
        how = "permanent"
        try:
            d.install_addon(str(XPI), temporary=False)
        except Exception as e:
            how = f"permanent refused ({str(e)[:80]}); used temporary dir"
            d.install_addon(str(EXTENSION), temporary=True)
        time.sleep(1.5)

        # 1
        popup = open_popup(d)
        opts_txt = [o.text for o in btn(d, "basket").find_elements(By.TAG_NAME, "option")]
        check(
            "1 install + popup renders, picker shows inbox",
            opts_txt == ["inbox"],
            f"install={how}; options={opts_txt}",
        )

        # 2
        btn(d, "name").send_keys("  ")
        btn(d, "create").click()
        got = wait(lambda: notice(d) == "Basket needs a name" and notice(d))
        btn(d, "name").clear()
        btn(d, "name").send_keys("options")
        btn(d, "create").click()
        ok = wait(lambda: state(d)["selected"] == "options")
        sel = btn(d, "basket").get_attribute("value")
        check(
            "2 create basket 'options' via UI; empty name errors",
            bool(got) and bool(ok) and sel == "options",
            f"empty notice={got!r}; selected={sel}",
        )

        # 3
        res = js(
            d,
            "const t = await browser.tabs.create({url: args[0], active: false}); return t.id;",
            VIDEO_Q,
        )
        tid = res
        js(d, "await browser.tabs.update(args[0], {active: true}); return 1;", tid)
        wait_tab(d, "/video/")
        r1 = send(d, {"kind": "addCurrent"})
        added = urls(d, "options")
        r2 = send(d, {"kind": "addCurrent"})
        js(
            d,
            "const t = await browser.tabs.create({url: args[0], active: true}); return t.id;",
            FORYOU,
        )
        wait_tab(d, "/foryou")
        r3 = send(d, {"kind": "addCurrent"})
        after = urls(d, "options")
        check(
            "3a addCurrent adds canonical URL (query stripped)",
            added == [VIDEO],
            f"urls={added}; notice={r1.get('notice')}",
        )
        check(
            "3b duplicate gives 'Already in' notice",
            (r2.get("notice") or "").startswith("Already in"),
            f"notice={r2.get('notice')!r}",
        )
        check(
            "3c /foryou gives 'No video on this page', adds nothing",
            r3.get("notice") == "No video on this page" and after == [VIDEO],
            f"notice={r3.get('notice')!r}; urls={after}",
        )
        js(
            d,
            "const [t] = await browser.tabs.query({url: args[0]}); await browser.tabs.update(t.id,{active:true}); return 1;",
            POPUP,
        )
        d.switch_to.window(popup)

        # 4
        u2, u3 = "https://www.tiktok.com/@a/video/2", "https://www.tiktok.com/@b/video/3"
        dispatch(d, {"type": "add", "basket": "options", "url": u2, "title": "second clip"})
        dispatch(d, {"type": "add", "basket": "options", "url": u3, "title": "third clip"})
        wait(lambda: len(ui_rows(d)) == 3)
        order = urls(d, "options")
        rm = d.find_elements(By.CSS_SELECTOR, "#items .remove")[1]
        rm.click()
        wait(lambda: len(urls(d, "options")) == 2)
        lab = wait(lambda: btn(d, "undo").text if btn(d, "undo").is_displayed() else None)
        check(
            "4a remove via row control; Undo label names it",
            urls(d, "options") == [order[0], order[2]] and lab == 'Undo: removed "second clip"',
            f"label={lab!r}",
        )
        btn(d, "undo").click()
        wait(lambda: len(urls(d, "options")) == 3)
        check(
            "4b Undo restores at same position",
            urls(d, "options") == order,
            f"{urls(d, 'options')}",
        )
        for key, nm in ((Keys.CONTROL, "Ctrl"), (Keys.META, "Cmd")):
            d.find_elements(By.CSS_SELECTOR, "#items .remove")[1].click()
            wait(lambda: len(urls(d, "options")) == 2)
            combo(d, key)
            ok = wait(lambda: urls(d, "options") == order)
            check(f"4c {nm}+Z in popup undoes the remove", bool(ok), f"{urls(d, 'options')}")

        # 5
        btn(d, "clear").click()
        wait(lambda: urls(d, "options") == [])
        empty = urls(d, "options") == [] and ui_rows(d) == []
        btn(d, "undo").click()
        ok = wait(lambda: urls(d, "options") == order)
        check(
            "5 Clear empties basket; Undo restores all",
            empty and bool(ok),
            f"empty_ok={empty}; restored={urls(d, 'options')}",
        )

        # 6
        type_and_click(d, "opts", "rename")
        a = wait(lambda: "opts" in state(d)["baskets"] and "options" not in state(d)["baskets"])
        type_and_click(d, "options", "rename")
        b = wait(lambda: "options" in state(d)["baskets"] and "opts" not in state(d)["baskets"])
        items_kept = urls(d, "options") == order
        check(
            "6a rename options -> opts -> options via UI",
            bool(a) and bool(b) and items_kept,
            f"first={bool(a)} back={bool(b)} items_kept={items_kept}",
        )
        type_and_click(d, "second", "create")
        wait(lambda: state(d)["selected"] == "second")
        dispatch(
            d,
            {
                "type": "add",
                "basket": "second",
                "url": "https://www.tiktok.com/@c/video/9",
                "title": "nine",
            },
        )
        wait(lambda: len(ui_rows(d)) == 1)
        btn(d, "delete").click()
        txt = None
        try:
            al = wait(lambda: d.switch_to.alert)
            txt = al.text
            al.accept()
        except Exception as e:
            txt = f"no dialog: {e}"
        gone = wait(lambda: "second" not in state(d)["baskets"])
        btn(d, "undo").click()
        back = wait(lambda: urls(d, "second") == ["https://www.tiktok.com/@c/video/9"])
        check(
            "6b delete non-empty basket (confirm accepted); Undo restores it",
            bool(gone) and bool(back),
            f"confirm={txt!r}; deleted={bool(gone)}; restored={bool(back)}",
        )
        dispatch(d, {"type": "select", "name": "options"})
        wait(lambda: btn(d, "basket").get_attribute("value") == "options")

        # 7
        btn(d, "copy").click()
        n = wait(lambda: notice(d) if notice(d).startswith(("Copied", "Could not")) else None)
        clip = js(
            d,
            "try { return await navigator.clipboard.readText(); } catch (e) { return 'READ-ERR ' + e; }",
        )
        match = clip == "\n".join(order)
        check("7 Copy all notice 'Copied 3 links'", n == "Copied 3 links", f"notice={n!r}")
        print(f"INFO  clipboard readback matches={match}; value={str(clip)[:120]!r}", flush=True)

        # 8
        def start():
            btn(d, "ingest").click()
            t0 = wait(lambda: btn(d, "ingest").text.startswith("Sending"))
            return btn(d, "ingest").text if t0 else None

        before = urls(d, "options")
        txt1 = start()
        time.sleep(1.1)
        txt2 = btn(d, "ingest").text
        btn(d, "ingest").click()
        wait(lambda: state(d)["pendingSend"] is None)
        ok = state(d)["pendingSend"] is None and urls(d, "options") == before
        check(
            "8a Ingest countdown shows and counts down; click cancels",
            ok and txt1 and "Sending 3 to ytk... Undo (" in txt1 and txt1 != txt2,
            f"{txt1!r} -> {txt2!r}",
        )
        start()
        btn(d, "undo").click()
        wait(lambda: state(d)["pendingSend"] is None)
        check(
            "8b cancel via Undo button",
            state(d)["pendingSend"] is None and urls(d, "options") == before,
            notice(d),
        )
        start()
        combo(d, Keys.META)
        wait(lambda: state(d)["pendingSend"] is None)
        check(
            "8c cancel via Cmd+Z",
            state(d)["pendingSend"] is None and urls(d, "options") == before,
            notice(d),
        )

        # 9
        start()
        d.close()
        d.switch_to.window(d.window_handles[0])
        open_popup(d)
        ps = state(d)["pendingSend"]
        shown = wait(lambda: btn(d, "ingest").text.startswith("Sending"))
        shown_txt = btn(d, "ingest").text
        btn(d, "ingest").click()
        wait(lambda: state(d)["pendingSend"] is None)
        check(
            "9 countdown survives popup close/reopen, then cancels",
            ps is not None
            and bool(shown)
            and state(d)["pendingSend"] is None
            and urls(d, "options") == before,
            f"pending_in_storage={ps is not None}; button={shown_txt!r}",
        )

        # 10
        st = js(
            d,
            "const r = await fetch('http://localhost:6969/api/ingest/status'); return {s: r.status, b: (await r.text()).slice(0,200)};",
        )
        check(
            "10a extension fetch GET /api/ingest/status",
            st.get("s") == 200 if isinstance(st, dict) else False,
            str(st),
        )
        po = js(
            d,
            "const r = await fetch('http://localhost:6969/api/ingest', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({urls: []})}); return {s: r.status, b: (await r.text()).slice(0,200)};",
        )
        check(
            "10b extension POST /api/ingest {urls:[]} reaches hub (expects 400)",
            isinstance(po, dict) and po.get("s") == 400,
            str(po),
        )

        d.set_context("chrome")
        cors = d.execute_script(
            "return Services.console.getMessageArray().map(m=>m.message).filter(m=>/CORS|Cross-Origin/i.test(m)).slice(-1)[0] || ''"
        )
        d.set_context("content")
        perm = js(
            d, "return await browser.permissions.contains({origins: ['http://localhost:6969/*']});"
        )
        print(f"INFO  host permission granted={perm}; console: {cors[:260]}", flush=True)

        # 11
        dispatch(d, {"type": "select", "name": "options"})
        w, h = 360, 600
        for _ in range(4):  # headless window size is not the viewport size; converge on it
            d.set_window_size(w, h)
            time.sleep(0.4)
            iw, ih = d.execute_script("return [innerWidth, innerHeight]")
            w, h = w + (360 - iw), h + (600 - ih)
        d.save_screenshot(str(SHOT))
        fonts = d.execute_script(
            "return {body:getComputedStyle(document.body).fontFamily, besley: document.fonts.check('14px Besley'),"
            " size:[innerWidth,innerHeight], scrollW: document.documentElement.scrollWidth}"
        )
        check(
            "11 screenshot saved", SHOT.exists() and SHOT.stat().st_size > 1000, f"{SHOT}; {fonts}"
        )
    finally:
        if d is not None:
            try:
                st = state(d)
                if st and st.get("pendingSend"):
                    dispatch(d, {"type": "cancelSend"})
            except Exception:
                pass
            d.quit()
    bad = results.count(False)
    print(f"\n{len(results) - bad} passed, {bad} failed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
