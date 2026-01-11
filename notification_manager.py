"""
Notification Manager - Manages notification display and logging.
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional


class NotificationManager:
    """Manages notifications: display, cooldown, and logging."""
    
    def __init__(self, log_file: str = "notification_log.json"):
        """
        Initialize notification manager.
        
        Args:
            log_file: Path to JSON file for notification logging
        """
        self.log_file = log_file
        self.active_notifications: Dict[str, Dict] = {}  # Track active notifications
        self.max_concurrent = 1  # Only one notification at a time
        self.notification_timeout_seconds = 5  # Standard notification display time
        
        # Load existing log
        self.load_log()
    
    def load_log(self) -> List[Dict]:
        """
        Load notification history from log file.
        
        Returns:
            List of logged notifications
        """
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []
    
    def save_log(self):
        """Save notification log to file."""
        try:
            log_data = self.get_all_notifications()
            with open(self.log_file, 'w') as f:
                json.dump(log_data, f, indent=2)
        except Exception as e:
            print(f"Error saving notification log: {e}")
    
    def log_notification(self, title: str, message: str, notification_type: str = "info") -> str:
        """
        Log a notification to the notification history.
        
        Args:
            title: Notification title
            message: Notification message
            notification_type: Type of notification (info, alert, error, warning)
            
        Returns:
            Notification ID
        """
        import time
        import uuid
        
        notif_id = str(uuid.uuid4())[:8]
        notification = {
            "id": notif_id,
            "timestamp": datetime.now().isoformat(),
            "unix_timestamp": time.time(),
            "title": title,
            "message": message,
            "type": notification_type
        }
        
        # Add to active tracking
        self.active_notifications[notif_id] = notification
        
        # Save to log
        self.save_log()
        
        return notif_id
    
    def close_notification(self, notif_id: str):
        """
        Mark a notification as closed.
        
        Args:
            notif_id: ID of notification to close
        """
        if notif_id in self.active_notifications:
            del self.active_notifications[notif_id]
    
    def close_oldest_notification(self):
        """
        Close the oldest active notification.
        
        Returns:
            ID of closed notification, or None if no active notifications
        """
        if self.active_notifications:
            # Get oldest by tracking creation order
            oldest_id = next(iter(self.active_notifications))
            self.close_notification(oldest_id)
            return oldest_id
        return None
    
    def get_active_notifications(self) -> List[Dict]:
        """
        Get list of currently active notifications.
        
        Returns:
            List of active notification dictionaries
        """
        return list(self.active_notifications.values())
    
    def get_all_notifications(self) -> List[Dict]:
        """
        Get all logged notifications from history.
        
        Returns:
            List of all logged notifications with metadata
        """
        return self.load_log()
    
    def clear_log(self):
        """Clear the notification log file."""
        try:
            if os.path.exists(self.log_file):
                os.remove(self.log_file)
        except Exception as e:
            print(f"Error clearing notification log: {e}")
    
    def should_show_notification(self) -> bool:
        """
        Check if a new notification should be shown.
        
        Returns:
            True if notification should be shown, False if max concurrent reached
        """
        return len(self.active_notifications) < self.max_concurrent
    
    def get_notification_log_summary(self, limit: int = 50) -> List[Dict]:
        """
        Get a summary of recent notifications for display.
        
        Args:
            limit: Maximum number of recent notifications to return
            
        Returns:
            List of notification summaries (most recent first)
        """
        all_notifs = self.load_log()
        # Sort by timestamp descending (most recent first)
        all_notifs.sort(key=lambda x: x.get('unix_timestamp', 0), reverse=True)
        return all_notifs[:limit]
