"""Send probes to any model through a shell command.

Contract: the command reads the prompt on stdin and writes the reply to
stdout. That keeps mirror vendor-neutral: wrap any API in a 5-line script.
"""
import subprocess
from concurrent.futures import ThreadPoolExecutor


def ask(cmd, prompt, timeout=120):
    try:
        out = subprocess.run(cmd, shell=True, input=prompt, capture_output=True,
                             text=True, timeout=timeout)
        if out.returncode != 0:
            return None, (out.stderr.strip() or f"exit {out.returncode}")[:300]
        return out.stdout.strip(), None
    except subprocess.TimeoutExpired:
        return None, "timeout"


def run(probes, cmd, workers=4, timeout=120, on_done=None):
    """Return probes with 'response' (or 'error') added, order preserved."""
    def one(p):
        reply, err = ask(cmd, p["prompt"], timeout)
        res = dict(p, response=reply) if err is None else dict(p, error=err)
        if on_done:
            on_done(res)
        return res

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, probes))
