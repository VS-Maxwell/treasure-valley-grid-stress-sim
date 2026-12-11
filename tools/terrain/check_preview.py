"""Check map controls and capture the offline preview in a local headless Chrome."""
import argparse
from pathlib import Path
import subprocess
import tempfile

MAP = Path(__file__).resolve().parents[2] / "docs/snake-unreal/preview/index.html"
CHECKS = """
<script>
const checks=[];
function check(value,name){if(!value)throw Error(name);checks.push(name)}
const before=c.toDataURL();
document.querySelector('#dams').click();
check(show.dams && before!==c.toDataURL(),'dam overlay');
document.querySelector('#old').click();
check(show.old,'regional footprint');
document.querySelector('#zoomIn').click();
check(zoom>1,'zoom');
document.querySelector('#fit').click();
check(zoom===1,'fit');
const plant=D.plants[0], xy=proj(...plant), rect=c.getBoundingClientRect();
const opts={bubbles:true,pointerId:1,clientX:rect.left+xy[0],clientY:rect.top+xy[1]};
drag=[opts.clientX,opts.clientY,cx,cy];
c.dispatchEvent(new PointerEvent('pointerup',opts));
check(document.querySelector('#readout').textContent.includes('MW'),'plant inspection');
const outcome=document.createElement('output');
outcome.id='interaction-tests-passed';
outcome.textContent=checks.join(', ');
document.body.append(outcome);
</script>
"""


def check_preview(page, browser, screenshot):
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        flags = [browser, "--headless", "--disable-gpu", "--disable-extensions",
                 "--no-first-run", "--hide-scrollbars", "--window-size=1440,1000",
                 "--virtual-time-budget=1800", f"--user-data-dir={stage/'profile'}"]
        text = page.read_text()
        test_page = stage / "test.html"
        test_page.write_text(text.replace("</html>", CHECKS + "</html>"))
        # Deny external DNS in this test to exercise the default offline view.
        flags.append("--host-resolver-rules=MAP * ~NOTFOUND")
        result = subprocess.run(flags + ["--dump-dom", test_page.as_uri()],
                                check=True, capture_output=True, timeout=35)
        if b'<output id="interaction-tests-passed">' not in result.stdout:
            raise RuntimeError("Browser did not report successful map interactions")
        if screenshot:
            subprocess.run(flags + [f"--screenshot={screenshot.resolve()}", page.resolve().as_uri()],
                           check=True, capture_output=True, timeout=35)
            if not screenshot.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError("Screenshot validation failed")
    print("Passed dam overlay, regional footprint, zoom, fit and plant inspection offline.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=Path, default=MAP)
    parser.add_argument("--browser", default="google-chrome")
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    check_preview(args.page, args.browser, args.screenshot)
