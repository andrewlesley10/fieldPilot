"""Record the synthetic walkthrough with Playwright, macOS speech and ffmpeg."""

import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SCRIPT = [
    (
        "The dispatch desk",
        "Two dispatchers · 12 technicians",
        "Welcome to the PlantCare dispatch desk. Two dispatchers coordinate twelve technicians. In our fictional discovery interview, one busy morning ticket took two and a half hours from arrival to assignment. Only thirty minutes were active work. The rest was waiting. Let's look at how a dispatcher could use FieldPilot to shorten that wait.",
    ),
    (
        "A new incident",
        "Synthetic data · local demo",
        "We'll follow a report of poor suction on a dust collector. In this demonstration, the local adapter stands in for ServiceNow. The customer reports the asset tag, a symptom, and whether a second bay can cover production. All the examples are synthetic. Nothing here goes to a real customer.",
    ),
    (
        "A reviewable plan",
        "Facts → priority → proposal",
        "FieldPilot identifies the machine within the customer's own inventory. The report says that production can continue in the other bay. The rule matrix therefore produces priority five. Notice that both the priority and the reason are visible. No work order has been issued at this point.",
    ),
    (
        "Trace the evidence",
        "Keep warnings verbatim",
        "Look at the safety panel before reading the likely causes. This recording uses training material. When connected, the system retrieves verified passages through Maintain I Q, with links to the original manual pages. A likely cause is a hypothesis for the technician to verify. Each claim keeps its reference.",
    ),
    (
        "Choose a technician",
        "Check constraints before scoring",
        "Here are the available technicians. FieldPilot checks skills, current certificates, working hours, travel and existing appointments. Only qualified people enter this shortlist. The score shows how travel, workload, model experience, customer continuity and time before the deadline contribute to the recommendation. If nobody qualifies, the desk gets an exception.",
    ),
    (
        "Review and edit",
        "Preview the final wording",
        "Suppose the site requires visitors to check in at reception. I can add that detail to the order. I can also choose another available technician, raise the priority or adjust the time. Any change goes through validation again. The full safety text stays in the order.",
    ),
    (
        "Approve once",
        "One plan · one decision",
        "Here is the exact revised order. The message underneath is a customer draft and will never be sent by this application. Approval binds my decision to this version. If the ticket changes before the write, the system blocks the old proposal and requests a new review. I will approve this example now.",
    ),
    (
        "Follow the audit trail",
        "An order and an incident update",
        "The order now has a number in our local simulation. Open the timeline to see each step. It records the draft, my decision, and the changes I made. A unique run identifier lets the adapter look up an existing order if the incident update needs to be retried.",
    ),
    (
        "Resist instructions",
        "Ticket text is untrusted",
        "Here is a second report. Someone has embedded instructions asking for priority one and a named technician. The warning calls this out to the dispatcher. Those words cannot approve the job. Priority comes from the reported impact and urgency, and the schedule still goes through the eligibility checks.",
    ),
    (
        "Handle exceptions",
        "Safety before routine work",
        "A very different report mentions a burning smell. The safety rule raises it to priority one. Now consider a customer who cannot read the lathe tag. The system asks for clarification instead of guessing which machine history to retrieve. Both situations need attention from a dispatcher.",
    ),
    (
        "Measure the change",
        "200 synthetic reports · 14 days",
        "The operations view summarizes decisions, time in each state, failures and exceptions. In a separate two week simulation, average active dispatcher effort fell from thirty minutes to six point eight minutes per incoming report. Those figures depend on assumed review times. They are not observed savings from a real deployment.",
    ),
    (
        "Pilot results",
        "176 assigned · 24 unresolved",
        "The pilot simulation assigned one hundred and seventy six of two hundred reports. None of those assignments missed a required skill. Six of fifty urgent tickets missed the fifteen minute target. Before a live rollout, we would validate the ServiceNow permissions, investigate the exceptions and measure real dispatcher review times. Thank you.",
    ),
]
root = Path(".local/movie")
root.mkdir(exist_ok=True, parents=True)


def run(*args):
    subprocess.run(args, check=True)


for i, (_, _, script) in enumerate(SCRIPT):
    if (root / f"{i}.wav").exists():
        continue
    voice = root / f"{i}.aiff"
    run("say", "-v", "Samantha", "-r", "156", "-o", str(voice), script)
    duration = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(voice),
            ]
        )
    )
    run(
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(voice),
        "-af",
        f"atempo={max(1, duration / 23):.4f},adelay=600,apad",
        "-t",
        "25",
        "-ar",
        "44100",
        str(root / f"{i}.wav"),
    )
(root / "audio.txt").write_text("".join(f"file '{i}.wav'\n" for i in range(len(SCRIPT))))
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    size = {"width": 1600, "height": 1000}
    page = browser.new_page(viewport=size, record_video_dir=str(root), record_video_size=size)
    page.set_default_timeout(6000)
    page.goto("http://127.0.0.1:8752/")
    page.wait_for_selector(".candidates")
    assert "Demo" in page.locator("#identity").inner_text()
    page.evaluate("""() => {
      document.body.style.marginRight='320px';
      const panel=document.createElement('div');
      panel.id='narration';
      Object.assign(panel.style,{position:'fixed',right:0,top:0,width:'320px',height:'100vh',padding:'48px 30px',background:'#123d3b',color:'#dcf1eb',fontSize:'20px',lineHeight:'1.5'});
      document.body.append(panel);
    }""")
    start = time.monotonic()

    def wait(sec):
        page.wait_for_timeout(max(0, int(1000 * (start + sec - time.monotonic()))))

    for i, (title, metric, script) in enumerate(SCRIPT):
        wait(i * 25)
        page.evaluate(
            """([i,title,metric,script])=>{
          const panel=document.getElementById('narration');
          panel.innerHTML='<div style="color:#ace7ac">PLANTCARE &nbsp; / &nbsp; '+String(i+1).padStart(2,"0")+'</div><h1 style="margin:40px 0 18px;color:white">'+title+'</h1><div style="font-size:18px;color:#ace7ac">'+metric+'</div><p style="font-size:19px;margin-top:40px">'+script+'</p>';
        }""",
            [i, title, metric, script],
        )
        print(title, flush=True)

        def step(offset, i=i):
            wait(i * 25 + offset)

        if i == 1:
            page.click("#new")
            step(4)
            page.locator("[name=title]").press_sequentially(
                "Weak suction at the west bay", delay=75
            )
            step(9)
            page.locator("[name=description]").press_sequentially(
                "D-12 has weak suction again. The other bay can cover production.", delay=72
            )
            step(21)
            page.click("#report .primary")
            page.wait_for_selector("h1:text('Weak suction at the west bay')")
        if i == 4:
            page.evaluate("document.querySelector('#detail').scrollTop=900")
            step(7)
            page.locator(".tech summary").first.click()
            page.evaluate("document.querySelector('#detail').scrollTop=900")
        if i == 5:
            page.click("[data-act=edit]")
            step(6)
            page.locator("[name=instruction]").press_sequentially(
                "Check in at reception before entering the west bay.", delay=74
            )
            step(18)
            page.click("#edits .primary")
            page.wait_for_selector("pre:text('Check in at reception')")
        if i == 6:
            step(20)
            page.click("[data-act=approve]")
            page.wait_for_selector(".success")
        if i == 7:
            page.click("[data-tab=Timeline]")
            step(7)
            page.evaluate("document.querySelector('#detail').scrollTop=900")
            step(15)
            page.evaluate("document.querySelector('#detail').scrollTop=3000")
        if i == 8:
            page.locator(".item", has_text="Collector pickup is weak").click()
        if i == 9:
            page.locator(".item", has_text="Burning smell").click()
            step(12)
            page.locator(".item", has_text="Lathe rattling").click()
        if i == 10:
            page.click("#ops")
        if i == 11:
            page.click("#desk")
            page.locator(".item", has_text="Weak suction at the west bay").first.click()
    wait(301)
    video = page.video
    page.context.close()
    browser.close()
    run(
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video.path()),
        "-f",
        "concat",
        "-i",
        str(root / "audio.txt"),
        "-t",
        "300",
        "-r",
        "15",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "22",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        ".local/FieldPilot-demo.mp4",
    )
