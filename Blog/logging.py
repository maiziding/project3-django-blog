"""动作日志仅记录事件与编号，不收集表单正文、口令和会话。"""
import json
import logging
from datetime import datetime, timezone


class EventFormatter(logging.Formatter):
    def format(self, record):
        row = {
            'timestamp_utc': datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            'level': record.levelname, 'event': record.getMessage(),
        }
        for name in ('user_id', 'post_id', 'status_code'):
            if hasattr(record, name):
                row[name] = getattr(record, name)
        if record.exc_info:
            row['traceback'] = self.formatException(record.exc_info)
        return json.dumps(row, ensure_ascii=False)
