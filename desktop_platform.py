"""Desktop capabilities without importing native Windows GUI on POSIX."""
import sys

import state_store

WINDOWS = sys.platform == "win32"
POSIX_DESKTOP = sys.platform.startswith("linux") or sys.platform == "darwin"

if WINDOWS:
    from windows_ui import Instance, Tray, show_existing
else:
    from posix_tray import Tray

    class Instance:
        """Per-user advisory lock; never delete the lock inode while in use."""
        def __init__(self):
            import fcntl
            path = state_store.state_path().parent / "instance.lock"
            path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            self.handle = path.open("a+b")
            try:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.acquired = True
            except BlockingIOError:
                self.acquired = False
            except BaseException:
                self.handle.close()
                raise

        def close(self):
            self.handle.close()

    def show_existing():
        return False
