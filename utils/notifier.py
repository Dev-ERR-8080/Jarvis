import threading
from plyer import audio, notification
from winotify import Notification
from plyer.platforms.win.notification import WindowsNotification 

def show_notification(title, message,timeout=5):
    notification.notify(
        title=title,
        message=message,
        timeout=timeout  # seconds
    )
    
def show_status_toast(title, message, sound=True):
    """
    Sends a Windows 10+ native notification (safe from WNDPROC errors).
    """
    try:
        def _notify():
            toast = Notification(
                app_id="Jarvis Assistant",
                title=title,
                msg=message,
                duration="short",
                icon=r"D:\jarvis\assets\jarvis_icon.png"  # optional path
            )
            
            toast.show()

        threading.Thread(target=_notify, daemon=True).start()

    except Exception as e:
        print(f"[TOAST ERROR] {e}")
        print(f"[STATUS] {title}: {message}")