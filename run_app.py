"""Starts the local review-texting web app. Used by start-windows.bat."""
import uvicorn

from app import config


def main() -> None:
    config.load_env()
    host = config.app_host()
    port = config.app_port()
    if host == "0.0.0.0":
        print("WARNING: the app is open to the office network. Use only on a locked-down office network.")
    print(f"Review Texts is running. Open http://localhost:{port} in your browser.")
    print("Press Ctrl+C in this window to stop it.")
    uvicorn.run("app.main:create_app", factory=True, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
