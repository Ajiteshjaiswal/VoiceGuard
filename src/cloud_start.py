
import os
import sys
import time
import signal
import subprocess
import urllib.request
import urllib.error


def shutdown(signum, frame):
    raise SystemExit(0)


def main():

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    env = os.environ.copy()

    public_port = env.get("PORT", "10000")
    backend_port = "8000"

    env["VOICEGUARD_API_URL"] = (
        f"http://127.0.0.1:{backend_port}"
    )

    # Isolate the public demonstration database.
    env["VOICEGUARD_DB_PATH"] = (
        "/tmp/voiceguard-demo.db"
    )

    # Do not expose a paid AI API to anonymous visitors.
    env["GEMINI_API_KEY"] = ""
    env["VOICEGUARD_PUBLIC_DEMO"] = "1"

    processes = []

    try:

        print("Starting VoiceGuard backend...", flush=True)

        backend = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "src.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                backend_port
            ],
            env=env
        )

        processes.append(backend)

        # Wait for the backend health endpoint.
        deadline = time.monotonic() + 60

        while True:

            if backend.poll() is not None:
                raise RuntimeError(
                    "Backend exited during startup."
                )

            try:

                with urllib.request.urlopen(
                    f"http://127.0.0.1:{backend_port}/health",
                    timeout=2
                ) as response:

                    if response.status == 200:
                        break

            except (urllib.error.URLError, TimeoutError):

                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        "Backend health check timed out."
                    )

                time.sleep(1)

        print("Backend is healthy.", flush=True)

        print(
            "Starting Streamlit dashboard...",
            flush=True
        )

        frontend = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "dashboard.py",
                "--server.address=0.0.0.0",
                f"--server.port={public_port}",
                "--server.headless=true",
                "--browser.gatherUsageStats=false",
                "--server.maxUploadSize=1"
            ],
            env=env
        )

        processes.append(frontend)

        # Keep both application processes supervised.
        while True:

            for process in processes:

                if process.poll() is not None:
                    raise RuntimeError(
                        "An application process stopped."
                    )

            time.sleep(1)

    finally:

        for process in reversed(processes):

            if process.poll() is None:
                process.terminate()

        for process in reversed(processes):

            try:
                process.wait(timeout=10)

            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
