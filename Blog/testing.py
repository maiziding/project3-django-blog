"""可选测试运行器：逐项保存结果，默认测试命令仍使用 Django 原运行器。"""
import json
import os
import unittest
from datetime import datetime, timezone
from pathlib import Path
from django.test.runner import DiscoverRunner

class EvidenceResult(unittest.TextTestResult):
    def write_record(self, test, status, err=None):
        path = Path(os.environ['BLOG_TEST_EVIDENCE'])
        row = {'timestamp_utc':datetime.now(timezone.utc).isoformat(), 'case':test.id(),
               'observed':status, 'passed':status=='passed'}
        if err:
            # 保存测试断言与异常的实际堆栈；测试仅使用临时账户和哨兵数据。
            row['traceback'] = self._exc_info_to_string(err, test)
        with path.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(row,ensure_ascii=False)+'\n')

    def addSuccess(self, test):
        super().addSuccess(test)
        self.write_record(test, 'passed')

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.write_record(test, 'failed', err)

    def addError(self, test, err):
        super().addError(test, err)
        self.write_record(test, 'error', err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            self.write_record(subtest, 'failed', err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.write_record(test, 'skipped')

class EvidenceRunner(DiscoverRunner):
    def get_resultclass(self):
        return EvidenceResult
