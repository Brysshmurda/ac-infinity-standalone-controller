"""
Single Instance Manager - Ensures only one instance of the application runs.
"""

import os
import sys
import time
from pathlib import Path


class SingleInstanceManager:
    """Manages single instance enforcement using a lock file."""
    
    def __init__(self, app_name="AC_Infinity_Controller"):
        """
        Initialize single instance manager.
        
        Args:
            app_name: Name for the lock file (without extension)
        """
        self.app_name = app_name
        self.lock_dir = Path(os.getenv('TEMP', os.path.expanduser('~'))) / f'{app_name}_locks'
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        self.lock_file = self.lock_dir / f'{app_name}.lock'
        self.is_owner = False
    
    def acquire_lock(self):
        """
        Try to acquire the lock.
        
        Returns:
            True if lock acquired (this is the first instance)
            False if another instance is running
        """
        try:
            # Try to create the lock file exclusively
            if self.lock_file.exists():
                # Lock file exists, check if process is still alive
                try:
                    with open(self.lock_file, 'r') as f:
                        pid = int(f.read().strip())
                    
                    # Check if process is still running
                    if self._is_process_alive(pid):
                        return False  # Another instance is running
                    else:
                        # Process is dead, remove stale lock
                        self.lock_file.unlink()
                except (ValueError, OSError):
                    # Invalid lock file, remove it
                    try:
                        self.lock_file.unlink()
                    except OSError:
                        pass
            
            # Create new lock file with current PID
            with open(self.lock_file, 'w') as f:
                f.write(str(os.getpid()))
            
            self.is_owner = True
            return True
        except OSError:
            return False
    
    def release_lock(self):
        """Release the lock file."""
        if self.is_owner:
            try:
                if self.lock_file.exists():
                    self.lock_file.unlink()
                self.is_owner = False
            except OSError:
                pass
    
    @staticmethod
    def _is_process_alive(pid):
        """
        Check if a process with given PID is still alive.
        
        Args:
            pid: Process ID to check
            
        Returns:
            True if process exists, False otherwise
        """
        try:
            # On Windows, use tasklist or os.kill with 0 (SIGTERM)
            if sys.platform == 'win32':
                import subprocess
                result = subprocess.run(
                    ['tasklist', '/FI', f'PID eq {pid}'],
                    capture_output=True,
                    text=True
                )
                # If the process is found, output will contain the PID
                return str(pid) in result.stdout
            else:
                # Unix-like systems
                os.kill(pid, 0)
                return True
        except (OSError, ProcessLookupError):
            return False
    
    def __del__(self):
        """Cleanup: release lock on destruction."""
        self.release_lock()
