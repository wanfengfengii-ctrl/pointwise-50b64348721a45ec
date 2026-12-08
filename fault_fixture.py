import multiprocessing
import signal
import threading
import traceback
from concurrent.futures import Future

WAIT = 60


class Gate:
    def __init__(self):
        self.arrived = threading.Event()
        self.released = threading.Event()

    def block(self):
        self.arrived.set()
        if not self.released.wait(WAIT):
            raise TimeoutError('fixture failed to release publication gate')

    def wait(self):
        if not self.arrived.wait(WAIT):
            raise TimeoutError('publisher did not reach fixture gate')

    def release(self):
        self.released.set()


class Pauses:
    def __init__(self):
        self._gates = {}
        self._lock = threading.Lock()

    def next(self, phase, space):
        gate = Gate()
        with self._lock:
            self._gates[phase, space] = gate
        return gate

    def __call__(self, phase, space):
        with self._lock:
            gate = self._gates.pop((phase, space), None)
        if gate is not None:
            gate.block()


def background(call, *args):
    result = Future()

    def work():
        try:
            result.set_result(call(*args))
        except Exception as exc:
            result.set_exception(exc)

    threading.Thread(target=work, daemon=True).start()
    return result


class TearNext:
    def __init__(self):
        self.armed = False

    def __call__(self, data):
        if not self.armed:
            return data
        self.armed = False
        return data[:-5]


def child_entry(send, action, path, case):
    try:
        send.send(('ready', action(path, case)))
    except Exception:
        send.send(('error', traceback.format_exc()))
        return
    finally:
        send.close()
    threading.Event().wait()


def stop_at_checkpoint(action, path, case):
    context = multiprocessing.get_context('spawn')
    receive, send = context.Pipe(duplex=False)
    child = context.Process(target=child_entry, args=(send, action, str(path), case))
    try:
        child.start()
    except Exception:
        receive.close()
        send.close()
        raise
    send.close()
    try:
        if not receive.poll(WAIT):
            raise TimeoutError(f'{case}: no checkpoint from writer')
        state, report = receive.recv()
        if state != 'ready':
            raise RuntimeError(report)
        child.kill()
        child.join(10)
        if child.exitcode != -signal.SIGKILL:
            raise RuntimeError(f'{case}: expected SIGKILL, got {child.exitcode}')
        return report, child.exitcode
    finally:
        receive.close()
        if child.is_alive():
            child.kill()
        child.join(10)
        if not child.is_alive():
            child.close()
