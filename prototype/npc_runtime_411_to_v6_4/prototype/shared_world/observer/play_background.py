"""Single writer for the local game; reads never wait on model inference."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Condition, Thread


def stop_for(row):
    if row.get('receipt', {}).get('accepted') is False or row['status'] == 'deferred':
        return '行动未执行'
    if row.get('receipt', {}).get('accepted') and row.get('action', {}).get('verb') in ('propose', 'respond', 'buy_request', 'buy_respond'):
        return '出现提议或回应'
    if any(event['kind'] in {'LabelRead', 'ReadingEnded', 'PracticeEnded', 'PreparationEnded', 'Traded',
                             'SettlingStarted', 'ProvisionalFoundation', 'FoundationStable', 'AttemptEnded'}
           for event in row.get('world_events', [])):
        return '世界记录了实际结果'
    return None


class Background:
    def __init__(self, session, slot=None):
        self.session = session
        self.slot = slot
        self.changed = Condition()
        self.running = self.busy = self.closed = False
        self.key_pause = True
        self.reason = '已暂停'
        self.revision = 0
        self.saved = bool(slot and slot.is_file())
        self.player = session.view()
        self.rows = session.rows
        self.count = len(self.rows)
        self.worker = Thread(target=self._loop, daemon=True)
        self.worker.start()

    def state(self, after=0, revision=None):
        with self.changed:
            index = min(max(0, after), self.count) if revision == self.revision else 0
            return dict(player=self.player, rows=self.rows[index:self.count],
                        background=dict(running=self.running, busy=self.busy, reason=self.reason, revision=self.revision,
                                        count=self.count, offset=index, saved=self.saved, can_save=self.slot is not None))

    def start(self, key_pause):
        with self.changed:
            if self.busy and not self.running:
                raise RuntimeError('等当前一步完成再继续')
            self.running, self.key_pause, self.reason = True, key_pause, '服务器后台推进中'
            self.changed.notify()

    def pause(self):
        with self.changed:
            self.running = False
            self.reason = '等待当前一步完成后暂停' if self.busy else '已暂停'

    def _publish(self):
        self.player = self.session.view()
        self.rows = self.session.rows
        self.count = len(self.rows)

    def _require_paused(self):
        if self.running or self.busy:
            raise RuntimeError('请先暂停并等这一决定落地')

    def manual(self, action):
        with self.changed:
            self._require_paused()
            self.busy = True
        try:
            return action()
        finally:
            with self.changed:
                self.busy = False
                self._publish()
                self.reason = '已暂停'

    def save(self):
        with self.changed:
            self._require_paused()
            if self.slot is None:
                raise ValueError('没有配置存档槽')
            file = None
            try:
                with NamedTemporaryFile(mode='w', dir=self.slot.parent, encoding='utf-8', delete=False) as stream:
                    file = Path(stream.name)
                    json.dump(self.session.checkpoint(), stream, ensure_ascii=False)
                file.replace(self.slot)
            finally:
                if file and file.exists():
                    file.unlink()
            self.saved = True
            self.reason = '已保存当前暂停点'

    def load(self):
        with self.changed:
            self._require_paused()
            if not self.saved:
                raise ValueError('没有可读取的存档')
            self.session.load_checkpoint(json.loads(self.slot.read_text(encoding='utf-8')))
            self.revision += 1
            self._publish()
            self.reason = '已载入，保持暂停'

    def close(self):
        with self.changed:
            self.running, self.closed = False, True
            self.changed.notify_all()

    def _loop(self):
        while True:
            with self.changed:
                self.changed.wait_for(lambda: self.closed or self.running)
                if self.closed:
                    return
                self.busy = True
            failure = None
            try:
                row = self.session.step()
            except Exception as error:
                row, failure = None, str(error)
            with self.changed:
                self.busy = False
                self._publish()
                if self.running:
                    reason = failure or ('本段没有可推进的 NPC' if row is None else
                                         row.get('reason', '模型未能形成动作') if row['status'] == 'planner_error' else
                                         stop_for(row) if self.key_pause else None)
                    if reason:
                        self.running, self.reason = False, reason
                    else:
                        self.changed.wait(timeout=0.3)
                elif self.reason == '等待当前一步完成后暂停':
                    self.reason = '已暂停'
